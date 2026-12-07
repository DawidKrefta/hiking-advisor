locals {
  registry_host = "${var.region}-docker.pkg.dev"
  image         = "${local.registry_host}/${var.project_id}/${google_artifact_registry_repository.app.repository_id}/hiking-advisor:${var.image_tag}"
  network_tag   = "${var.name_prefix}-app"
}

# --- APIs (safe if already enabled) ---

resource "google_project_service" "services" {
  for_each = toset([
    "compute.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "secretmanager.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

# --- Private container registry ---

resource "google_artifact_registry_repository" "app" {
  location      = var.region
  repository_id = "${var.name_prefix}-repo"
  description   = "Hiking Advisor images (private)"
  format        = "DOCKER"

  depends_on = [google_project_service.services]
}

# --- OpenAI API key (Secret Manager) ---
# Terraform creates only the empty secret. The key itself is added with
# gcloud (see README), so it never appears in .tf files, tfvars, or the
# Terraform state file.

resource "google_secret_manager_secret" "openai_api_key" {
  secret_id = "${var.name_prefix}-openai-api-key"

  replication {
    auto {}
  }

  depends_on = [google_project_service.services]
}

# --- Runtime identity for the VM: pull images + read the one secret ---

resource "google_service_account" "vm" {
  account_id   = "${var.name_prefix}-vm"
  display_name = "Hiking Advisor VM"

  depends_on = [google_project_service.services]
}

resource "google_artifact_registry_repository_iam_member" "vm_reader" {
  project    = var.project_id
  location   = var.region
  repository = google_artifact_registry_repository.app.name
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.vm.email}"
}

resource "google_secret_manager_secret_iam_member" "vm_secret_reader" {
  secret_id = google_secret_manager_secret.openai_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.vm.email}"
}

# --- Networking: a fixed public IP + one open port ---

# Static IP so the public URL stays the same when the VM is replaced
# (e.g. deploying a new image_tag).
resource "google_compute_address" "app" {
  name   = "${var.name_prefix}-ip"
  region = var.region

  depends_on = [google_project_service.services]
}

resource "google_compute_firewall" "app" {
  name    = "${var.name_prefix}-allow-${var.api_port}"
  network = "default"

  allow {
    protocol = "tcp"
    ports    = [tostring(var.api_port)]
  }

  source_ranges = [var.allow_cidr]
  target_tags   = [local.network_tag]

  depends_on = [google_project_service.services]
}

# --- The VM: pulls the image and runs it on boot ---
# Changing image_tag changes the startup script, which makes Terraform
# replace the VM; the static IP keeps the URL unchanged.

resource "google_compute_instance" "app" {
  name         = "${var.name_prefix}-vm"
  machine_type = var.machine_type
  zone         = var.zone
  tags         = [local.network_tag]

  boot_disk {
    initialize_params {
      image = "projects/ubuntu-os-cloud/global/images/family/ubuntu-2204-lts"
      size  = 30
      type  = "pd-balanced"
    }
  }

  network_interface {
    network = "default"
    access_config {
      nat_ip = google_compute_address.app.address
    }
  }

  service_account {
    email  = google_service_account.vm.email
    scopes = ["cloud-platform"]
  }

  metadata_startup_script = templatefile("${path.module}/startup.sh.tftpl", {
    image         = local.image
    registry_host = local.registry_host
    project_id    = var.project_id
    secret_id     = google_secret_manager_secret.openai_api_key.secret_id
    openai_model  = var.openai_model
    port          = var.api_port
  })

  depends_on = [
    google_artifact_registry_repository_iam_member.vm_reader,
    google_secret_manager_secret_iam_member.vm_secret_reader,
    google_compute_firewall.app,
  ]
}
