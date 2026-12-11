# Task cell01-operator: conveyor sorter (described the way an operator would)

Paste everything below the line into the AI assistant, unchanged. Save its answer as
`bench/submissions/<model-name>/cell01_operator.st` (only the code).

---

I need PLC code (Structured Text, IEC 61131-3, a PROGRAM called SortCell) for our sorting
conveyor. Just give me the code.

Signals we have: B1_BoxAtPusher (BOOL input, sensor in front of the pusher), B2_Outfeed (BOOL
input, sensor at the end of the belt), IsReject (BOOL input from the camera, true when the box at
the pusher is bad), EStop (BOOL input, true when the emergency stop is pressed). Outputs: Motor
(BOOL, runs the belt) and Pusher (BOOL, pushes a box off the belt).

The belt runs and carries boxes to the end. When a bad box reaches the pusher, the belt has to
stop and the pusher kicks the box off. Good boxes just go through. E-stop stops everything right
away. Sometimes boxes get stuck at the end of the belt, and last month the motor kept running
against a stuck box and burned the belt, so if something sits at the end sensor for more than
about 3 seconds the belt has to stop. Our PLC scans every 10 ms.
