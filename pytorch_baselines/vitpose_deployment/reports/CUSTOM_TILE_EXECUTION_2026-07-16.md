# WholeBody Pose Phase 2 — custom GEMM tile execution record

Date: 2026-07-16
Target: `xczu5eg-sfvc784-1-e`
Tools: Vitis HLS/Vivado 2023.1
Status: `NOT_ACCEPTED` — no Transformer engine expansion and no deployment claim

## Scope

This run implemented and tested fixed `16x16` signed INT8 GEMM tiles with signed
INT32 output. SD image, PetaLinux, Jupyter, DPU overlay, and board execution were
not performed. `phase1_ip_first` was not modified.

## Software golden model

- Source: `vitpose_deployment/src/vitpose_deployment/gemm16_golden.py`
- Test: `vitpose_deployment/tests/test_gemm16_golden.py`
- RED evidence: initial collection failed with
  `ModuleNotFoundError: vitpose_deployment.gemm16_golden`.
- GREEN evidence: `7 passed in 1.12s`.
- Cases: random INT8, zero, extrema, wrong shape, wrong dtype.

Command:

```powershell
.venv\Scripts\python.exe -m pytest vitpose_deployment\tests\test_gemm16_golden.py -q
```

## Baseline 256-MAC tile

Location: `phase2_vitpose_accel/hls/gemm16_int8`

Interface:

- A/B: 16 packed 128-bit words, one row per word.
- C: 64 packed 128-bit words, four INT32 results per word.
- Three independent AXI4 master bundles: `gmem_a`, `gmem_b`, `gmem_c`.
- AXI-Lite control and HLS `ap_ctrl_hs`; generated `interrupt` output.
- HLS generated driver header is the ABI authority.

Generated register map:

- `AP_CTRL=0x00`, `GIE=0x04`, `IER=0x08`, `ISR=0x0c`
- `a_words=0x10` (64-bit)
- `b_words=0x1c` (64-bit)
- `c_words=0x28` (64-bit)

Functional results:

- C simulation: PASS, six cases.
- HLS synthesis: PASS, target 3.333 ns, estimated 2.433 ns.
- RTL co-simulation: PASS, 6/6 transactions and bit-exact post-check.
- HLS latency: 123 cycles / 0.410 us.
- HLS resources: 256 DSP, 48 BRAM18K, 12,599 FF, 12,041 LUT.
- AXI deterministic stall test: PASS after two test-infrastructure fixes.
  Observed non-zero stalls: A AR=1, B AR=1, C AW=1, C W=1; 6/6
  transactions and bit-exact post-check.

AXI stall test attempts:

1. Periodic READY gate: rejected because C AW stall count was zero; test issued
   `$fatal` instead of accepting a false positive.
2. Forced-first-handshake gate: first elaboration failed because the gate
   register was declared after use.
3. Declaration-order fix: simulation and post-check passed. The first wrapper
   expected an outer `cosim_design` PASS string that `sim.bat` does not print;
   the final evidence validator checks four markers, 6/6 completion, two
   bit-exact messages, and absence of fatal/mismatch.

Routed baseline result:

- Fully routed, zero failed/unrouted nets.
- Setup WNS `0.092 ns`, TNS `0.000 ns`.
- Hold WNS `0.019 ns`, THS `0.000 ns`.
- Unconstrained internal endpoints: 0.
- LUT 4,914 / 117,120 (4.20%).
- FF 13,540 / 234,240 (5.78%).
- BRAM tiles 6 / 144 (4.17%).
- DSP 256 / 1,248 (20.51%).
- URAM 0 / 64.
- Gate failure: setup WNS is below required `0.20 ns` by `0.108 ns`.
- Worst setup path: `ap_loop_init_int_reg/C` to a DSP A input.
- DRC: 100 `DPIP-2` DSP input-pipelining warnings and one `RTSTAT-10` warning;
  no Critical Warning or Error.

Post-route `AggressiveExplore` did not modify the netlist because Vivado skips
setup optimization when WNS is already non-negative. WNS remained `0.092 ns`.

## Full DSP-register directive

Attempted `config_schedule -enable_dsp_full_reg` in a separate HLS solution.

- First command used an invalid 2023.1 syntax with trailing `true`; parser
  reported `Unknown option 'true'`.
- Correct flag syntax synthesized successfully.
- Baseline and full-register DSP RTL SHA-256 were identical:
  `E6C9A5A44A24E3895899702BCD1B016689A5A231C5DCBADA9FDED45359B4ED06`.
- Conclusion: the option was already effectively enabled and did not solve the
  timing path.

## Grouped 4x64-MAC variant

Location: `phase2_vitpose_accel/hls/gemm16_int8_grouped`

- Four independent four-row modules, 64 DSP each.
- C simulation and RTL co-simulation: PASS.
- HLS latency: 122 cycles / 0.407 us.
- HLS resources: 256 DSP, 48 BRAM18K, 20,883 FF, 17,650 LUT.
- Vivado run exceeded 20 minutes and was terminated after preserving the log.
- Router reported CLB congestion; intermediate results included setup WNS
  `-2.214 ns`, TNS `-519.701 ns`, hold WNS `-1.868 ns`, then setup WNS
  `-2.160 ns`, TNS `-1372.124 ns`.
- Conclusion: reducing local control fanout by duplicating hierarchy increased
  routing cost and is `NOT_ACCEPTED`.

## Baseline Explore strategy

Fresh baseline run used `place_design -directive Explore`, pre-route
`phys_opt_design -directive AggressiveExplore`, and
`route_design -directive AggressiveExplore`.

- Exceeded the 15-minute bound and was terminated.
- An initialization WNS of `0.208 ns` was not signoff evidence: at that point
  there were 20,824 failed nets and hold WNS `-0.999 ns`.
- Initial routing reported local congestion and 2,094 tight setup/hold pins.
- Conclusion: no completed routed checkpoint; `NOT_ACCEPTED`.

## Reused 64-MAC variant

Location: `phase2_vitpose_accel/hls/gemm16_int8_reuse64`

- One 64-MAC engine reused across four row groups.
- C simulation and RTL co-simulation: PASS, six cases and 6/6 transactions.
- HLS latency: 256 cycles / 0.853 us.
- HLS resources: 64 DSP, 48 BRAM18K, 17,598 FF, 9,318 LUT.
- The group loop remained sequential with trip count 4; it was not unrolled.
- Vivado run exceeded the 10-minute bound and was terminated.
- Initialization setup WNS `0.392 ns` was not signoff evidence because 18,772
  nets were failed/unrouted and hold WNS was `-1.004 ns`.
- Router subsequently reported CLB congestion.
- OOC routing also emitted many missing `HD.PARTPIN_LOCS` warnings for AXI
  ports, making raw top-level OOC routing a poor proxy for final block-design
  integration.
- Conclusion: currently the best microarchitecture, but still `NOT_ACCEPTED`
  until a fully routed implementation passes all gates.

## Current decision

- Baseline 256-MAC: functionally accepted, timing `NOT_ACCEPTED`.
- Grouped 4x64-MAC: `NOT_ACCEPTED` due congestion and timeout.
- Reuse64: functionally accepted and preferred for the next iteration, but
  hardware `NOT_ACCEPTED` because no completed route exists.
- No 2/4-tile replication.
- No LayerNorm, Softmax, GELU, layer controller, or full Transformer engine.
- No bitstream, PetaLinux, SD image, or board claim.

## Next bounded action

Integrate the reuse64 IP into a minimal Phase 2 block design with SmartConnect
or AXI interconnect and clock/reset IP so AXI endpoints are internal rather than
unconstrained OOC partition pins. Run `100/150/300 MHz` implementation there.
Only if that routed design has setup/hold TNS=0, setup WNS>=0.20 ns, no
unconstrained endpoints, and no Critical Warning should reuse64 receive the
single-tile hardware acceptance gate.
