output "run_url" {
  description = "Public HTTPS link to the app."
  value       = google_cloud_run_v2_service.app.uri
}

output "image" {
  description = "Full image reference to build and push."
  value       = local.image
}

output "artifact_registry_repo" {
  value = google_artifact_registry_repository.app.repository_id
}

output "secret_id" {
  description = "Secret Manager secret that holds the OpenAI key."
  value       = google_secret_manager_secret.openai_api_key.secret_id
}

output "logs_cmd" {
  description = "Read recent logs from both containers (for debugging)."
  value       = "gcloud run services logs read ${google_cloud_run_v2_service.app.name} --region=${var.region} --limit=50"
}

output "destroy_reminder" {
  value = "Billing is on a personal account. When testing is done: terraform destroy"
}
