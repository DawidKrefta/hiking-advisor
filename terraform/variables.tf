variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "Region for Artifact Registry and Cloud Run."
  type        = string
  default     = "us-central1"
}

variable "name_prefix" {
  description = "Short prefix for resource names."
  type        = string
  default     = "hiking"
}

variable "image_tag" {
  description = "Version tag of the image to deploy (e.g. v0.1.0). Required: every deploy names an explicit version."
  type        = string

  validation {
    condition     = can(regex("^v[0-9]+\\.[0-9]+\\.[0-9]+$", var.image_tag))
    error_message = "image_tag must be a semantic version like v0.1.0."
  }
}

variable "openai_model" {
  description = "OpenAI model name passed to the app."
  type        = string
  default     = "gpt-4.1-mini"
}

variable "run_service_name" {
  description = "Cloud Run service name; it becomes part of the https://NAME-...run.app URL."
  type        = string
  default     = "ridgeline"
}

variable "run_min_instances" {
  description = "Instances kept warm. 0 = scale to zero (cheapest, ~10-30 s cold start after idle). Set 1 for demos/grading."
  type        = number
  default     = 0
}

variable "run_max_instances" {
  description = "Upper bound on instances (caps cost if the public link gets heavy traffic)."
  type        = number
  default     = 3
}
