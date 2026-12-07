terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.40"
    }
  }

  # Shared state in a GCS bucket so every teammate's Terraform sees the same
  # resources (and two people can't apply at once: GCS state is locked).
  # The bucket is created once by hand (see README) because Terraform can't
  # store its state in a bucket it hasn't created yet. Backend blocks can't
  # use variables, so the name is written out here.
  backend "gcs" {
    bucket = "ieor4577-fp-tfstate"
    prefix = "hiking-advisor"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}
