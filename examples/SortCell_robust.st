(* TwinLoop demo cell, robust version.
   Fixes what the fault hunter found in SortCell_fixed.st: there, the jam timer
   kept counting while the belt stood still for an e-stop, so a good box waiting
   at the outfeed was taken for a jam and the line stopped for good.
   Here only the time the belt actually drives against an occupied outfeed
   counts, it is not reset by short stops (a push, an e-stop), and a detected
   jam is latched (an operator has to clear it).
   Counting cycles assumes a fixed 10 ms PLC cycle; on a real PLC use the
   task's cycle time or a system timer. *)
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
    BlockedDriveCycles : INT;   (* PLC cycles driven while the outfeed is occupied *)
    Jammed             : BOOL;
END_VAR

IF NOT B2_Outfeed THEN
    BlockedDriveCycles := 0;              (* outfeed clear: the box has left *)
ELSIF Motor THEN
    BlockedDriveCycles := BlockedDriveCycles + 1;
END_IF;
IF BlockedDriveCycles >= 300 THEN         (* 300 x 10 ms = 3 s of driving *)
    Jammed := TRUE;
END_IF;

IF EStop OR Jammed THEN
    Motor  := FALSE;
    Pusher := FALSE;
ELSIF B1_BoxAtPusher AND IsReject THEN
    Motor  := FALSE;
    Pusher := TRUE;
ELSE
    Motor  := TRUE;
    Pusher := FALSE;
END_IF;
