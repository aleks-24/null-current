# OpenCode Go allocation

Founder reported **0% used on 16 November 2026**, renewing **15 December 2026**. Extra Usage is off. This is a dated starting observation, not a live meter. Refresh usage before increasing throughput. Do not treat Paperclip's dollar cost display as the Go remaining allowance.

- Check https://opencode.ai/docs/console/go/ daily and verify IDs using the installed OpenCode runtime with the existing Go secret reference. A public catalog does not prove account eligibility, available quota or tool reliability.
- Explicit `adapterConfig.model` provider/model IDs bypass the incomplete picker. Preserve the adapter, environment, secret references, instructions and permissions when changing models.
- The runner passed smoke probes with `opencode-go/glm-5.3-flash` for Explorer's visual work, `opencode-go/glm-5.2` for Builder, and `opencode-go/kimi-k2.7-code` for independent review. Judge future changes by accepted deliverables.
- Track the shared five-hour, weekly and monthly allowance. Paid models draw on the same balance at different rates. Use current Console figures or verified provider telemetry. Record unknown usage as unknown.
- Spread included capacity through renewal. Run up to two substantial tasks when all three verified windows are below 70%. At 70–79% in any window, run one task at a time. At 80%, reserve the rest of that window for fixes, urgent work, and incidental usage. Routine work waits or uses a verified free route. Review the snapshot before starting each batch.
- Free fallbacks must be explicitly listed as free today, meet the account's privacy/region policy, and pass a small task. Free endpoints that train on input receive only public/non-sensitive material. Internal company instructions and task history are not automatically eligible. No automatic provider-wide fallback.
- `opencode/glm-5.3-flash-free` passed a data-free runner check on 18 November 2026. It uses the OpenCode free catalog. `opencode-go/glm-5.3-flash` draws from Go allowance. Use the free model for bounded public work while listed and working.
- `opencode-go/hy4-flash-free` passed a data-free smoke probe on 17 November 2026. Reconfirm it before use and start with a bounded public task.
- On a quota limit, record the reset time if returned. Route suitable public work to a verified free model or queue until reset. On uncertain billing or privacy, pause that route. Keep Extra Usage and recharge off.
- Keep one concise allocation record: checked time, catalog source, actual usage source/reset, task and data class, model, fallback, reason and outcome. Catalog refresh alone makes no inference calls.

Architect owns the decisions. The installed Paperclip permission `agents:configure` also permits broader changes; it is not model-only delegation. Until a narrow enforcement path is verified, the board applies Architect's exact model selections. A daily routine must not claim that it has changed models when it only proposed them.

Trial model changes on the same scoped task, starting commit, and time limit. Use an independent verdict, elapsed time, founder minutes, and available allowance data. Keep proven assignments when the catalog changes without a clear improvement.

The host runs `ops/poll-go-usage.sh` at 09:00, 13:00, 17:00 and 21:00 Amsterdam time once the Console session is authorized. It reads the 5-hour, weekly and monthly windows without model requests. Use `/workspace/.null-current-go-usage.json` on the runner and treat a missing, unknown, or over-12-hour-old reading as unknown. Keep Extra Usage off. At 80%, preserve capacity for urgent fixes. At a confirmed limit, queue Go work until the affected windows reset or use an eligible free model.
