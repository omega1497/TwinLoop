(* TwinLoop demo cell, v2.
   Has the jam timer, so it passes all 4 standard tests.
   Hidden bug: the reject branch is checked BEFORE the e-stop. If the e-stop is
   pressed while a reject box is at the pusher, the pusher keeps firing.
   The fixed tests press the e-stop at t = 5 s, when no reject is at the pusher,
   so they miss it. The fault hunter finds it. *)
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
VAR
    JamTimer : TON;
END_VAR

JamTimer(IN := B2_Outfeed, PT := T#3S);

IF B1_BoxAtPusher AND IsReject THEN
    Motor  := FALSE;
    Pusher := TRUE;
ELSIF EStop OR JamTimer.Q THEN
    Motor  := FALSE;
    Pusher := FALSE;
ELSE
    Motor  := TRUE;
    Pusher := FALSE;
END_IF;
