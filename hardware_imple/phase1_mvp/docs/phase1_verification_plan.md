# Phase 1 Verification Plan

## Defender Scope

The Defender implementation builds the minimum Verilog data path:

- AXI4-Stream frame generator.
- AXI4-Stream protocol checker.
- preprocessing placeholder.
- tensor formatter placeholder.
- double-buffer manager.
- dummy DPU consumer.
- integrated top.
- Vivado XSIM scripts.

## Attacker Scope

The Attacker verification loop tries to break protocol and ownership assumptions without relying on waveform-only judgement.

The testbench checks:

- normal frame flow;
- random `TREADY` backpressure;
- long `TREADY` low;
- reset before frame;
- reset during frame;
- reset between frames;
- slow dummy DPU consumer;
- buffer full / no overwrite through no-drop backpressure;
- no consume before write complete;
- no write before free;
- write address bound;
- frame marker alignment;
- line marker alignment;
- buffer state recovery after reset.

## Pass/Fail Rule

The testbench prints exactly one final result:

```text
PHASE1_MVP_PASS
```

or

```text
PHASE1_MVP_FAIL error_count=<N>
```

Expected-failure attacker injections are counted separately. They pass only when the checker or buffer manager detects the injected issue.

## Run

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_mvp"
scripts\run_phase1_sim.bat
```

Manual Vivado fallback:

```bat
"C:\Xilinx\2025.1\Vivado\bin\vivado.bat" -mode batch -source scripts\run_phase1_sim.tcl
```
