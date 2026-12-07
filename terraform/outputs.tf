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

output "external_ip" {
  value = google_compute_address.app.address
}

output "app_url" {
  description = "Public link to the app."
  value       = "http://${google_compute_address.app.address}:${var.api_port}"
}

output "startup_log_cmd" {
  description = "See what the VM's startup script did (for debugging)."
  value       = "gcloud compute ssh ${google_compute_instance.app.name} --zone=${var.zone} --command='sudo tail -50 /var/log/hiking-startup.log; sudo docker ps -a'"
}

output "destroy_reminder" {
  value = "Billing is on a personal account. When testing is done: terraform destroy"
}
