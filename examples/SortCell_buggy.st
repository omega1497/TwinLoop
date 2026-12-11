(* TwinLoop demo cell, v1 WITH THE BUG used in the demo:
   nothing stops the belt when a box jams at the outfeed.
   TwinLoop's "Box jam at outfeed" test fails on this version. *)
PROGRAM SortCell
VAR_INPUT
    B1_BoxAtPusher : BOOL;
    B2_Outfeed     : BOOL;
    IsReject       : BOOL;
    EStop          : BOOL;
END_VAR
VAR_OUTPUT
    Motor  : BOOL;
    Pusher : BOOL;
END_VAR

IF EStop THEN
    Motor  := FALSE;
    Pusher := FALSE;
ELSIF B1_BoxAtPusher AND IsReject THEN
    Motor  := FALSE;
    Pusher := TRUE;
ELSE
    Motor  := TRUE;
    Pusher := FALSE;
END_IF;
