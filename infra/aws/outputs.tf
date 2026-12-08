output "dashboard_url" {
  value = "http://${aws_instance.parity.public_ip}:3200"
}

output "ssh" {
  value = "ssh ubuntu@${aws_instance.parity.public_ip}"
}
