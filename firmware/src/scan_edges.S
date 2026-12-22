/*
 * The routine that changes the line pins. It is written in assembly so that
 * the instruction sequence, and therefore the cycle count, is fixed. One
 * routine serves every edge, so the first pin write is at the same cycle
 * after the call for every edge (no branch precedes it).
 *
 * Every edge is "break before make": both ports are cleared first, so a line
 * never has its high and low pins on at once and an old pattern is off before
 * the new one is on.
 *
 * Cycle accounting (AVRxt: out 1, movw 1, sbiw 2, breq 1 not taken / 2 taken,
 * brne 2 taken / 1 not taken). Cycle 0 is the first instruction.
 *
 *   out A,r1 @0   out D,r1 @1   out A,first_a @2   out D,first_d @3
 *   movw @4   sbiw r26,0 @5-6   breq @7 (taken to the end when loops == 0)
 *   loop @8 .. 4*loops+6
 *   out A,r1 @4*loops+7   out D,r1 @4*loops+8
 *   out A,second_a @4*loops+9   out D,second_d @4*loops+10
 *
 * The loop takes 4*loops-1 cycles: (loops-1) passes of sbiw+brne taken (4
 * cycles) and a last pass of sbiw+brne not taken (3 cycles).
 *
 * A pattern with anode and cathode pins on one port is complete at the single
 * out that writes that port (@2 for port A, @3 for port D). With the pins on
 * both ports it is complete at @3. The next edge starts clearing at its own
 * @0 (port A) or @1 (port D). So a lit pattern written as `first` stays lit
 * for 4*loops+5 cycles (one port) or 4*loops+4 (two ports); a dark `first`
 * followed by a lit `second` is dark from the first clearing write until the
 * lit pattern is complete, 4*loops+9 cycles (one port) or 4*loops+10 (two
 * ports). When loops == 0, a lit pattern stays lit until the next edge's
 * clearing write, 2 cycles (one port) or 3 (two ports) less than the time
 * between the edges. slice.h defines the overhead constants from these
 * figures.
 *
 * r1 is the zero register, which a C interrupt handler has already cleared.
 * r16 (fifth argument) is only read.
 */

#include <avr/io.h>

    .section .text

; void scan_apply_edge(uint8_t first_a, uint8_t first_d, uint16_t loops,
;                      uint8_t second_a, uint8_t second_d);
; args r24, r22, r21:r20, r18, r16
; loops == 0: stop after the first pattern. Otherwise wait `loops` loops, then write the second pattern.
    .global scan_apply_edge
    .type scan_apply_edge, @function
scan_apply_edge:
    out VPORTA_OUT, r1
    out VPORTD_OUT, r1
    out VPORTA_OUT, r24
    out VPORTD_OUT, r22
    movw r26, r20
    sbiw r26, 0
    breq 2f
1:
    sbiw r26, 1
    brne 1b
    out VPORTA_OUT, r1
    out VPORTD_OUT, r1
    out VPORTA_OUT, r18
    out VPORTD_OUT, r16
2:
    ret
    .size scan_apply_edge, .-scan_apply_edge
