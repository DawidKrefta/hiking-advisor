variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "Region for Artifact Registry and the VM's subnet."
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "Compute zone for the VM."
  type        = string
  default     = "us-central1-a"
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

variable "machine_type" {
  description = "VM size. e2-standard-2 = 2 vCPU / 8 GB RAM; the app needs ~2 GB for the model + index."
  type        = string
  default     = "e2-standard-2"
}

variable "api_port" {
  description = "Port the app listens on (host and container)."
  type        = number
  default     = 8000
}

variable "allow_cidr" {
  description = "Who may reach the app. 0.0.0.0/0 = anyone (public link)."
  type        = string
  default     = "0.0.0.0/0"
}

variable "openai_model" {
  description = "OpenAI model name passed to the app."
  type        = string
  default     = "gpt-4.1-mini"
}
