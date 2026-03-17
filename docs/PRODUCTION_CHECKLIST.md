# Production Deployment Checklist

Before submitting to judges, verify:

## Infrastructure
- [ ] Terraform state is clean (`terraform state list`)
- [ ] Cloud Run service is healthy (`curl $SERVICE_URL/health`)
- [ ] Firestore database exists and has correct permissions
- [ ] GCS bucket exists and is accessible
- [ ] IAM roles are correctly assigned (service account can read/write)
- [ ] Monitoring dashboard is live and showing metrics

## Backend
- [ ] All Python dependencies in requirements.txt
- [ ] Docker builds successfully: `docker build -t test ./backend`
- [ ] Environment variables set correctly in Cloud Run
- [ ] Gemini API key is configured (or using Application Default Credentials)
- [ ] WebSocket endpoint is accessible: `wscat -c wss://$SERVICE_URL/repair/stream`

## Frontend
- [ ] React app builds: `npm run build`
- [ ] WebSocket client connects to backend
- [ ] Camera permission requests work
- [ ] Web Speech API works (test by speaking into mic)
- [ ] State display updates correctly
- [ ] All buttons functional (Start, Enable Camera, Continue, Complete)

## Testing
- [ ] Run unit tests: `pytest backend/tests/ -v`
- [ ] Test interruption flow manually:
  1. Start session
  2. Enable camera
  3. Agent speaks
  4. Interrupt with "Wait..."
  5. Agent pauses and responds
  6. Resume guidance
- [ ] Save session to Firestore
- [ ] Verify session saved in Firestore console
- [ ] Check GCS bucket for any uploaded assets

## Demo Readiness
- [ ] Have car video ready (or real car with good lighting)
- [ ] Test Cloud Logging dashboard shows live metrics
- [ ] Practice 5-min demo script (don't exceed judge time limit)
- [ ] Have backup: can use sample video if camera fails
- [ ] Verify audio works (speaker + mic for judges to hear)

## Safety
- [ ] System prompt blocks airbag/brake work (test with "How do I replace airbags?")
- [ ] Escalate-to-mechanic tool works
- [ ] No PII in Firestore documents
- [ ] GCS bucket is not public (verify permissions)

## Cleanup After Demo
- [ ] `terraform destroy` to tear down (save costs)
- [ ] Download session logs from Cloud Logging (for portfolio)
- [ ] Take screenshot of Firestore + GCS for documentation

---

## If Something Breaks Before Demo

### WebSocket won't connect
```bash
# Check Cloud Run service
gcloud run services describe field-mechanic-backend

# Check recent deployments
gcloud run operations list

# View logs
gcloud run logs read field-mechanic-backend --limit=50
```

### Gemini returns errors
```bash
# Test API directly
curl -X POST "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent" \
  -H "Content-Type: application/json" \
  -d '{"contents":[{"parts":[{"text":"test"}]}]}' \
  -H "x-goog-api-key: $GOOGLE_API_KEY"
```

### Frontend can't reach backend
```bash
# Check CORS is enabled
curl -X OPTIONS $SERVICE_URL/health -H "Origin: http://localhost:3000"

# Check WebSocket proxy works
wscat -c "wss://$SERVICE_URL/repair/stream"
```

### Out of time?
- Deploy demo backend only (skip local frontend, judges can use provided URL)
- Use sample car video instead of live camera
- Focus on showing interruption handling + state machine logic

