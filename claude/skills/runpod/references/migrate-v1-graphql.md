# Old API to REST API v2

- REST v1 (`https://rest.runpod.io/v1`) was retired on 2026-11-15. The host no longer resolves, so old code fails with a DNS error, not with a clear message.
- GraphQL (`https://api.runpod.io/graphql`) still answers, but it is deprecated and retires in early 2027. Do not write new code for it.
- Full list: [migration guide](https://docs.runpod.io/api-reference-v2/migrate-from-v1.md).

| REST v1 | REST v2 (`https://api.runpod.io/v2`) |
| - | - |
| `/networkvolumes`, `/endpoints`, `/containerregistryauth` | `/network-volumes`, `/serverless`, `/registries` |
| `POST /pods/{id}/stop`, `/start`, `/restart` | `POST /pods/{id}/action` with `{"action": "stop"}` |
| list returns an array | list returns `{"pods": [...], "pagination": {...}}` |
| `imageName`, `containerDiskInGb` | `image`, `disk` |
| `gpuTypeIds: [...]`, `gpuCount` | `gpu: {"id": ..., "count": ...}`, one type only |
| `computeType: CPU`, `cpuFlavorIds`, `vcpuCount` | `cpu: {"id": ..., "vcpuCount": ...}` |
| `cloudType` | `cloud` |
| `networkVolumeId`, `volumeInGb`, `volumeMountPath` | `mounts.network[]` or `mounts.persistent` |
| `dockerEntrypoint`, `dockerStartCmd` (arrays) | `entrypoint`, `cmd` (arrays) |
| `allowedCudaVersions`, `minCudaVersion` | the same names, inside `gpu` |
| `publicIp`, `portMappings` | `ssh.direct`, `runtime.ports` |
| `desiredStatus` | `status`; `RUNNING` does not prove that the container is up |
| volume `dataCenterId` | `dataCenter` |

Silent changes: no default ports, no default 20 GB volume, and server-side filters such as `?desiredStatus=` are ignored.

Removed: pod `reset`, spot pods (`interruptible`), savings plans, GPU fallback lists, `countryCodes`, bandwidth and public IP filters.

GraphQL differs in three more ways: `env` is a list of `{key, value}`, `ports` is one string, and `gpuTypeId` is singular. `podStop`, `podResume` and `podTerminate` become `/pods/{id}/action`; `podFindAndDeployOnDemand` becomes `POST /pods`; `gpuTypes` becomes `/catalog/gpus`. Only `podResumeZeroGpu`, which starts a pod without a GPU to rescue its volume disk, has no v2 version.

Old `runpodctl` verbs: `get pod` is now `pod list` or `pod get`, `create pod` is `pod create`, `remove pod` is `pod delete`, `ssh --podId ID` is `ssh info ID`. The flags `--stop-after` and `--terminate-after` were removed in 2.12.
