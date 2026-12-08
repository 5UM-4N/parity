variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "instance_type" {
  type    = string
  default = "t3.medium"
}

variable "key_name" {
  type        = string
  description = "existing EC2 key pair for ssh"
}

variable "admin_cidr" {
  type        = string
  description = "only this range can reach ssh and the dashboard, e.g. 203.0.113.4/32"
}

variable "repo" {
  type    = string
  default = "https://github.com/ThiruvarankanM/parity.git"
}

variable "ref" {
  type    = string
  default = "main"
}
