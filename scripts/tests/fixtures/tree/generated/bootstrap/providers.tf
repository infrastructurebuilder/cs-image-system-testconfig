# A synthetic bootstrap root's providers.tf (T008): its backend block names the
# bootstrap root's state file (decision D4; research R6).
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.81"
    }
    google = {
      source  = "hashicorp/google"
      version = ">= 5.0"
    }
  }
  backend "s3" {
    bucket       = "example-state-bucket"
    encrypt      = true
    key          = "statefiles/example/bootstrap.tfstate"
    profile      = "example-profile"
    region       = "us-east-2"
    use_lockfile = true
  }
}

provider "aws" {
  region = var.aws_region
}

provider "google" {
  project = var.gcp_project
}
