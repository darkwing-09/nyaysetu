#!/bin/bash
set -e
echo "1. Registering user..."
curl -s -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123","full_name":"Test User","phone":"1234567890"}' | jq
echo -e "\n\n2. Logging in..."
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}' | jq -r .access_token)
echo "Got token: ${TOKEN:0:10}..."
echo -e "\n\n3. Creating complaint..."
COMPLAINT_ID=$(curl -s -X POST http://localhost:8000/api/v1/complaints/create \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Theft","description":"My bike was stolen","input_type":"manual","incident_district":"Delhi"}' | jq -r .id)
echo "Created complaint ID: $COMPLAINT_ID"
echo -e "\n\n4. Generating FIR..."
curl -s -X POST http://localhost:8000/api/v1/fir/generate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"complaint_id\":\"$COMPLAINT_ID\"}" | jq
