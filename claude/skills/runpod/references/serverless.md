# Serverless

Use Serverless for request/response work that scales up and down. Use pods for training, notebooks, debugging and long-running services.

## Manage endpoints

`https://api.runpod.io/v2/serverless` (list, create) and `/serverless/{id}` (read, edit, delete). Also `/workers`, `/workers/{workerId}/logs`, `/releases` and `/metrics/...` below an endpoint. Billing is at `/billing/serverless`; `/billing/endpoints` now means Model APIs.

A create needs `name`, `type` (`QUEUE` or `LOAD_BALANCER`), `scaling`, an `image` or `templateId`, and `gpu.pools` or `cpu`. The full body is in the [create reference](https://docs.runpod.io/api-reference-v2/serverless/create-a-serverless-endpoint.md).

- `gpu.pools` takes pool IDs such as `ADA_24`: the `pool` field in `gpu-types`, not a GPU name.
- `workers.min` above 0 bills all the time. Ask before you set it.
- `flashboot` is `OFF` by default. Set `timeout` (milliseconds) yourself.
- Network volumes mount at `/runpod-volume`, not `/workspace`.

## Call a queue endpoint

Base URL `https://api.runpod.ai/v2/{endpoint_id}` (note `.ai`), same bearer key:

```text
POST /run                    async; body up to 10 MB; result kept 30 minutes
POST /runsync?wait=120000    waits for the result; body up to 20 MB; result kept 1 minute
GET  /status/{job_id}
GET  /status-sync/{job_id}   waits for the result of an async job
GET  /stream/{job_id}
POST /cancel/{job_id}
POST /retry/{job_id}         only for FAILED or TIMED_OUT jobs
POST /purge-queue            drops all waiting jobs: needs approval
GET  /health
```

The payload goes in `{"input": {...}}`. A job runs for at most 10 minutes unless you set `policy.executionTimeout`. A retry after a network error can create a second, billed job. Source: [operation reference](https://docs.runpod.io/serverless/endpoints/operation-reference.md), [send requests](https://docs.runpod.io/serverless/endpoints/send-requests.md).

Load-balancing endpoints have no queue: call `https://{endpoint_id}.api.runpod.ai/YOUR_PATH`. Check the endpoint's `type` before you assume `/run` works. This matters for vLLM, which exists in both forms.

## Worker basics

- Load the model outside the handler.
- Validate `job["input"]` before GPU work.
- Pass large inputs and results as object-storage URLs or volume paths.
- Use cached models or a network volume, so workers do not download weights again.
