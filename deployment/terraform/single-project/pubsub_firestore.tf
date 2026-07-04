# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# 1. Pub/Sub Ingestion Topic
resource "google_pubsub_topic" "expense_ingestion" {
  name    = "expense-ingestion"
  project = var.project_id
}

# 2. Pub/Sub Subscription (Pull)
resource "google_pubsub_subscription" "expense_processor" {
  name                 = "expense-processor"
  topic                = google_pubsub_topic.expense_ingestion.name
  project              = var.project_id
  ack_deadline_seconds = 20
}

# 3. Firestore Native Database
resource "google_firestore_database" "database" {
  project     = var.project_id
  name        = "(default)"
  location_id = "nam5" # Multi-region North America or region-based, defaults to nam5
  type        = "FIRESTORE_NATIVE"

  # Delete protection is recommended for production databases, but disabled here for easy demo recreation
  delete_protection_state = "DELETE_PROTECTION_DISABLED"
  
  depends_on = [google_project_service.services]
}
