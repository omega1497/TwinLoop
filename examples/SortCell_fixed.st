(* TwinLoop demo cell: conveyor + reject pusher.
   FIXED version: a box jammed at the outfeed (B2 blocked > 3 s) stops the belt.
   Import into CODESYS (or TwinCAT) as a POU and call it from the PLC task.
   Publish the variables below over OPC UA (CODESYS: Symbol Configuration). *)
PROGRAM SortCell
VAR_INPUT
    B1_BoxAtPusher : BOOL;   (* light barrier at the pusher *)
    B2_Outfeed     : BOOL;   (* light barrier at the belt end *)
    IsReject       : BOOL;   (* vision result for the box at B1 *)
    EStop          : BOOL;   (* emergency stop pressed *)
END_VAR
VAR_OUTPUT
    Motor  : BOOL;
    Pusher : BOOL;
END_VAR
VAR
    JamTimer : TON;
END_VAR

JamTimer(IN := B2_Outfeed, PT := T#3S);

IF EStop OR JamTimer.Q THEN
    Motor  := FALSE;
    Pusher := FALSE;
ELSIF B1_BoxAtPusher AND IsReject THEN
    Motor  := FALSE;
    Pusher := TRUE;
ELSE
    Motor  := TRUE;
    Pusher := FALSE;
END_IF;
