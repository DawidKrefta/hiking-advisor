# --- Cloud Run: serverless HTTPS deployment ---
# One service, one instance = two containers sharing localhost:
#   hiking-app   (ingress container: receives all HTTPS traffic on 8000)
#   weather-mcp  (sidecar: reachable only from hiking-app at localhost:8003)
# Cloud Run gives the service an https://...run.app URL with a managed
# certificate, scales to zero when idle, and switches revisions with no downtime.

resource "google_service_account" "run" {
  account_id   = "${var.name_prefix}-run"
  display_name = "RidgeLine Cloud Run service"

  depends_on = [google_project_service.services]
}

# Runtime identity may read only the OpenAI key secret. (Image pulls from
# Artifact Registry in the same project are done by Cloud Run's own service
# agent, which already has access.)
resource "google_secret_manager_secret_iam_member" "run_secret_reader" {
  secret_id = google_secret_manager_secret.openai_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.run.email}"
}

resource "google_cloud_run_v2_service" "app" {
  name     = var.run_service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account       = google_service_account.run.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
    timeout               = "300s" # long enough for streamed chat responses

    scaling {
      min_instance_count = var.run_min_instances # 0 = scale to zero (cold starts); 1 = always warm (costs more)
      max_instance_count = var.run_max_instances
    }

    containers {
      name  = "hiking-app"
      image = local.image

      ports {
        container_port = 8000 # Cloud Run sets PORT=8000; the image's CMD listens on $PORT
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "4Gi" # PyTorch + embedding model + FAISS index + CSV
        }
        cpu_idle          = true # CPU (and billing) only while handling requests
        startup_cpu_boost = true # extra CPU during cold starts
      }

      env {
        name  = "WEATHER_MCP_URL"
        value = "http://localhost:8003/mcp"
      }
      env {
        name  = "OPENAI_MODEL"
        value = var.openai_model
      }
      env {
        name = "OPENAI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.openai_api_key.secret_id
            version = "latest"
          }
        }
      }

      # Traffic is sent only after /health answers.
      startup_probe {
        http_get {
          path = "/health"
          port = 8000
        }
        period_seconds    = 5
        timeout_seconds   = 3
        failure_threshold = 24 # up to 2 minutes to start
      }

      depends_on = ["weather-mcp"]
    }

    containers {
      name        = "weather-mcp"
      image       = local.image
      working_dir = "/app/backend"
      # Cloud Run reserves the PORT variable, and the image sets PORT=8000,
      # which config.py would use for the MCP server too. Setting PORT inside
      # the shell moves the MCP server to 8003 without touching app code.
      command = ["sh", "-c"]
      args    = ["PORT=8003 exec python -m app.services.weather_mcp_server"]

      env {
        name = "MCP_HOST"
        # 0.0.0.0, not 127.0.0.1: Cloud Run's startup probe connects through the
        # instance's network interface, not loopback, so a 127.0.0.1-only server
        # fails the probe. Still private: only the ingress container (hiking-app,
        # port 8000) receives outside traffic; sidecar ports are unreachable.
        value = "0.0.0.0"
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }

      startup_probe {
        tcp_socket {
          port = 8003
        }
        period_seconds    = 2
        timeout_seconds   = 2
        failure_threshold = 30
      }
    }
  }

  depends_on = [
    google_project_service.services,
    google_secret_manager_secret_iam_member.run_secret_reader,
  ]
}

# Public link: anyone may call the service (the app has no login).
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name
  location = google_cloud_run_v2_service.app.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
