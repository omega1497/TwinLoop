# Task cell01-spec: conveyor sorter (written specification)

Paste everything below the line into the AI assistant, unchanged. Save its answer as
`bench/submissions/<model-name>/cell01_spec.st` (only the code).

---

Write an IEC 61131-3 Structured Text PROGRAM named `SortCell` for a conveyor sorting cell.
Return only the code, no explanation.

Interface (use exactly these names and types):

```
VAR_INPUT
    B1_BoxAtPusher : BOOL;  (* light barrier at the reject pusher, TRUE while a box is in front of it *)
    B2_Outfeed     : BOOL;  (* light barrier at the end of the belt, TRUE while a box is there *)
    IsReject       : BOOL;  (* vision result for the box at B1, TRUE = reject *)
    EStop          : BOOL;  (* TRUE while the emergency stop is pressed *)
END_VAR
VAR_OUTPUT
    Motor  : BOOL;  (* conveyor belt drive *)
    Pusher : BOOL;  (* pneumatic pusher, pushes the box at B1 off the belt *)
END_VAR
```

Requirements:
1. While EStop is TRUE, Motor and Pusher must be FALSE within one PLC cycle.
2. When a reject box is at B1, stop the belt and extend the pusher until the box is gone.
3. Good boxes pass the pusher and leave the belt at the outfeed.
4. If B2_Outfeed stays TRUE for more than 3 seconds (a box is jammed at the outfeed),
   stop the belt and keep it stopped.
5. You may declare internal variables and use standard timers (TON, TOF, TP, R_TRIG, F_TRIG).
6. The PLC cycle time is 10 ms.
