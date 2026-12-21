# Limits of the write-return markers

The pinned Go 1.27.4 `crypto/tls/conn.go` source sends the shutdown alert through sendAlertLocked → writeRecordLocked → write. Line 1035 is the write-error branch; line 1037 follows a nil-error return from write. Line 1478 follows sendAlertLocked returning, irrespective of error.

Offline disassembly of the retained optimized target confirms the call at source line 1034 is followed by an error-interface test; the nil branch jumps to the block containing 1037, and the error branch enters 1035. Source-line resolution receipts and actual top stack locations remain required. No target memory or runtime variables were inspected.

Important limit: the write helper has a buffering branch (lines 948–950). A 1037 marker establishes nil-error TLS-helper return, not by itself an underlying socket write. Line 954 lies after the underlying connection Write returns, on the non-buffering path. The separately declared final observation pairs 954 and 1037 in the same notification goroutine, ordered by debugger stops, to establish underlying Write return followed by nil error. Neither observation would establish peer receipt, nor the physical instant a reset packet was generated. Entry into an error branch says nothing about the specific error value unless independently observed.

All debugger pauses can perturb scheduling. UTC controller receipt timestamps and Python exception-observation timestamps share the runner wall clock but are not network timestamps; clock adjustment, observation delay and debugger scheduling limit their interpretation. Original strict endpoint outcomes are preserved independently.

Offline disassembly of the same retained optimized target also places the 954 marker immediately after the indirect underlying Write call at 953. The location-only runtime records agree with that mapping; no receiver fields or data buffers were read.
