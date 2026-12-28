# Checkpoint 5 — Performance testing

Measurements taken on 27 December 2026 using commit `6266d8c` of SWE-Project-AG and the Locust file in this branch. These are local observations, not a production capacity guarantee.

## Users and HTTP sequences

A participant joins an event, reads its details and polls its questions:

1. `GET /join/{code}` and `GET /api/join/{code}`
2. `GET /api/sessions/{id}` roughly every five seconds
3. `GET /api/sessions/{id}/questions` roughly every two seconds
4. In the mixed profile, occasionally `POST /api/sessions/{id}/questions` and `POST` or `DELETE /api/sessions/{id}/questions/{questionId}/vote`

Locust maintains separate cookies for each simulated participant. In the mixed profile, each question poll has a 2% chance of submitting a question and a 10% chance of voting or withdrawing a vote on a random question.

One presenter creates a separate event with `POST /api/sessions?title=...` and polls its event details and presenter question list every five seconds. This presenter uses a separate event from the participants, so the benchmark does not measure presenter moderation on the participants' event. One simulated user is reserved for the presenter. Thus a test of 200 users includes 199 participants.

The test does not model typing, duplicate suggestions, grouping, login, mobile rendering or AI response latency. HTTP submission responses can finish before background classification. Response-time percentiles include errors, which may return faster than successful requests.

## Environment and method

- Apple M4, 10 host CPU cores, 16 GiB RAM, macOS 26.6.2.
- Docker Desktop 29.4.1 reported 10 CPUs and approximately 7.75 GiB RAM. Another project stack was running at the same time and shared the machine.
- Locust 2.47.0 and Python 3.14.6 ran on the host. HTTP requests went to an isolated Docker Compose stack at `127.0.0.1:18080`.
- The isolated stack used its own event, question and RabbitMQ volumes. Ollama read the existing model volume, with `qwen3:4b`. Event data and queues were separate from the normal stack.
- All simulated clients shared one source IP. This represents clients behind a shared NAT and triggers the gateway's per-IP limits. It does not measure independent client IPs.
- Each short run lasted 45 seconds including ramp-up, at up to 25 users per second. Confirmation runs lasted 120 seconds including ramp-up. Each run was performed once. There was no separate steady-state warm-up or repetition.
- The initial event had 10 questions. The mixed-100 run added 38. The raised-limit short runs began with approximately 48 questions, and mixed-200 added 86. Both longer confirmation runs used the resulting 134 questions. The AI continued processing in the background.

For illustration, we use **zero HTTP failures and p95 below one second for the questions-list endpoint** as a local usability target. This is a measurement criterion for this report, not a course requirement or a defined product SLA.

## Results with the current gateway

The current gateway allows 120 API reads/s per IP, with a burst of 240. The write and expensive-operation limits are unchanged.

| Workload | Simulated users | Requests | Failures | Overall mean | Overall p95 | Questions p95 |
|---|---:|---:|---:|---:|---:|---:|
| Read-only | 25 | 808 | 0 | 21 ms | 51 ms | 52 ms |
| Read-only | 100 | 3,206 | 0 | 25 ms | 73 ms | 76 ms |
| Read-only | 200 | 6,103 | 619 (10.1%) | 23 ms | 78 ms | 83 ms |
| Read-only | 400 | 8,851 | 2,782 (31.4%) | 16 ms | 55 ms | 58 ms |
| Mixed | 100 | 3,418 | 0 | 28 ms | 80 ms | 86 ms |

All recorded failures in the 200- and 400-user read-only runs were HTTP 429 responses from the gateway. At 400, some joins were rejected and users stopped/retried, so 400 users were not all necessarily participating successfully. The low response times in these failed runs include fast rejections and should not be read as evidence of good performance.

Among these short runs, **100 total simulated users** were the highest tested level that met the illustrative target with the current configuration. The mixed-100 run included 38 question submissions and 199 vote operations. See the five-minute comparison below for measurements with 134 questions.

## Isolating the gateway limit

As an experiment only, an isolated gateway used **300 reads/s and burst 600 per IP**, retaining the original write and expensive-operation limits. The production defaults remain 120 reads/s and burst 240. The workload and database state differed between short runs as described above.

| Workload | Users | Duration | Questions | Requests | Failures | Overall p95 | Questions p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Read-only | 200 | 45 s | about 48 | 6,094 | 0 | 260 ms | 260 ms |
| Read-only | 400 | 45 s | about 48 | 10,995 | 0 | 460 ms | 480 ms |
| Mixed | 200 | 45 s | 48 → 134 | 6,583 | 0 | 400 ms | 440 ms |
| Read-only | 400 | 120 s | 134 | 27,241 | 51 (0.19%) | 3,700 ms | 4,200 ms |
| Read-only | 200 | 120 s | 134 | 16,547 | 0 | 860 ms | 970 ms |

The experiment shows that the original per-IP read limit can reject a shared classroom connection. The longer run also shows that increasing that limit alone does not establish that 400 users are usable: with 134 questions the p95 list response reached 4.2 seconds and 51 requests received 429. At 200 users the longer run met the illustrative target narrowly, at 970 ms p95 for the list. These results are single samples and the workloads were not identical, so repeat runs with controlled question counts and distinct client IPs are needed before selecting a deployment limit.

During the mixed workload, one RabbitMQ snapshot showed 46 classification messages waiting and one being processed. A later snapshot of the event showed 107 of 134 questions classified. These are snapshots, not classification-latency measurements. A successful question submission does not imply its category is ready.

## Five-minute comparison with the current gateway

After the first measurements, the same event with **134 questions** was tested for five minutes at each level, using the original 120 reads/s per-IP limit. One presenter was included in each total.

| Workload | Users | Requests | Failures | Overall mean | Overall p95 | Questions p95 |
|---|---:|---:|---:|---:|---:|---:|
| Read-only | 100 | 20,920 | 0 | 60 ms | 270 ms | 300 ms |
| Read-only | 150 | 31,390 | 0 | 236 ms | 570 ms | 580 ms |
| Read-only | 200 | 33,904 | 0 | 1,699 ms | 3,400 ms | 3,500 ms |

The 200-user result shows that the gateway limit is not the only constraint. With the larger question list, responses slowed enough that the offered request rate fell to approximately 113 requests/s. The zero-failure result therefore does not meet the illustrative one-second p95 target. At 150 users this single run met the target. During that run, one instantaneous Docker sample showed the isolated question service at approximately 149% CPU, meaning roughly one and a half CPU cores. This is a sample, not a measured average or proof of the cause.

An exploratory change that reduced repeated conversion of public questions was tested at 200 users for five minutes with the original limit. The faster request throughput reached the gateway limit and yielded 5,339 HTTP 429 responses out of 41,413 requests. Because this introduced failures, the experimental application change was discarded. Its Locust statistics are retained for transparency, but its source patch is not part of this deliverable.

## Changes and next measurements

The existing Locust workload was extended with a presenter user. A separate virtual environment and isolated Compose deployment made it possible to test without modifying normal event data. No production application or gateway limits were changed.

The tests suggest that a classroom behind one IP may need a higher read allowance or a different policy. A change to the deployed limit needs further measurements because it also changes protection against excessive traffic. For larger events, measure list-query and serialization costs, payload size, the event-service lookup on every poll, worker/CPU usage and AI queue delay before choosing an optimization. Repeat tests, use multiple generator IPs and exercise the presenter on the same event, duplicate suggestions and grouping.

## Reproducing

Create a Python environment and install Locust:

```bash
python3 -m venv /tmp/liveqa-checkpoint5-venv
. /tmp/liveqa-checkpoint5-venv/bin/activate
pip install -r tests/load/requirements.txt
```

With Docker running and a previously downloaded Ollama model, choose the name of its existing volume. The example below uses the default volume from the main Compose project. The performance stack reads this volume without writing to it and creates separate databases and queues.

```bash
export PERF_OLLAMA_VOLUME=swe-project-ag_ollama-models
docker compose -p liveqa-checkpoint5 -f docker-compose.yml -f tests/load/compose.yml up -d gateway rabbitmq
```

Create a dedicated event, then add ten questions to it. The cookie jar keeps the presenter's cookie for API operations during setup.

```bash
curl -c /tmp/liveqa-presenter-cookies -X POST 'http://127.0.0.1:18080/api/sessions?title=Checkpoint5'
```

Read the returned `id` and `join_code`, then replace `EVENT_ID` and `ABC123` in the following commands:

```bash
for i in $(seq 1 10); do
  curl -X POST "http://127.0.0.1:18080/api/sessions/EVENT_ID/questions" \
    -H 'Content-Type: application/json' -d "{\"text\":\"How does example $i work?\"}"
done
```

Run Locust:

```bash
locust -f tests/load/locustfile.py --host http://localhost:18080 \
  --event-code ABC123 --workload mixed --headless -u 100 -r 25 -t 45s \
  --csv documentation/performance/results/my-run
```

To reproduce the experimental gateway limit without editing the project gateway configuration:

```bash
sed -e 's/rate=120r\/s/rate=300r\/s/' \
    -e 's/zone=api_reads burst=240/zone=api_reads burst=600/' \
    gateway/nginx.conf.template > /tmp/liveqa-perf-gateway.conf.template
cat > /tmp/liveqa-perf-rate.yml <<'YAML'
services:
  gateway:
    volumes:
      - /tmp/liveqa-perf-gateway.conf.template:/etc/nginx/templates/default.conf.template:ro
YAML
docker compose -p liveqa-checkpoint5 -f docker-compose.yml \
  -f tests/load/compose.yml -f /tmp/liveqa-perf-rate.yml up -d --no-deps gateway
```

To stop the isolated containers while preserving the test volumes, run:

```bash
docker compose -p liveqa-checkpoint5 -f docker-compose.yml -f tests/load/compose.yml down
```

Use a dedicated test event. The mixed profile writes questions and votes, and the presenter creates a separate event. The CSV files in [results](results/) contain Locust's per-endpoint statistics, failure reports when errors occurred, and time histories for the longer runs. The sampled aggregate rows may differ slightly from the final console summary because CSV files are written periodically.
