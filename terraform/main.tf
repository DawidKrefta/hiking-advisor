locals {
  registry_host = "${var.region}-docker.pkg.dev"
  image         = "${local.registry_host}/${var.project_id}/${google_artifact_registry_repository.app.repository_id}/hiking-advisor:${var.image_tag}"
}

# --- APIs (safe if already enabled) ---

resource "google_project_service" "services" {
  for_each = toset([
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "secretmanager.googleapis.com",
    "run.googleapis.com",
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

# The service that runs the app is in cloudrun.tf.
