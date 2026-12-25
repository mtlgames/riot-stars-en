; Proportional English for the 8x8 name font (units, classes, weapons, skills in status panels and lists).
; A name is letter pairs like all other text. It is drawn here into tiles of the font sheet that held kana (116 of them:
; "ring" positions 0-115), and the window's tile map gets those tiles. A tile that a map still shows is never reused.
; Included by glyph.asm. Equates per EXE (tools/insert.py): CAVE2, LOADIMAGE, DRAWSYNC, LO1, LO2 (map value of ring
; positions 0 and 61), MAP1/MAP1N, MAP2/MAP2N (tile maps in RAM, halfwords), KOUSEI (1 = tile codes, else sheet indexes).
RING1	equ 61
RINGN	equ 116
FRAME	equ 0x200
S_RECT	equ 0x10
S_USED	equ 0x18		; RINGN bytes
S_PIX	equ 0x90		; 10 tiles * 32 bytes, 4bpp
S_REGS	equ 0x1D0

.org CAVE2
; a0 = letter pairs, a1 = most words to read -> v0 = tiles, their map values in tcodes (0-terminated)
small:
	addiu	sp, sp, -FRAME
	sw	ra, S_REGS(sp)
	sw	s0, S_REGS+4(sp)
	sw	s1, S_REGS+8(sp)
	sw	s2, S_REGS+12(sp)
	sw	s3, S_REGS+16(sp)
	sw	s4, S_REGS+20(sp)
	sw	s5, S_REGS+24(sp)
	sw	s6, S_REGS+28(sp)
	move	s0, a0
	move	s1, a1
	move	s2, zero		; pen
	move	s4, zero		; pen after the last visible letter
	addiu	t0, sp, S_USED
	addiu	t1, sp, S_REGS
@@clear:
	sw	zero, 0(t0)
	addiu	t0, t0, 4
	bne	t0, t1, @@clear
	nop
@@word:
	beqz	s1, @@drawn
	addiu	s1, s1, -1
	lhu	s3, 0(s0)
	addiu	s0, s0, 2
	beqz	s3, @@drawn
	ori	t0, zero, 0x8140
	beq	s3, t0, @@space
	srl	t0, s3, 15
	bnez	t0, @@drawn		; end code (or a stray kanji)
	nop
	jal	letter
	srl	a0, s3, 8
	jal	letter
	andi	a0, s3, 0xFF
	b	@@word
	nop
@@space:
	b	@@word
	addiu	s2, s2, 6
@@drawn:
	addiu	s4, s4, 6		; the last column holds only shadow: no tile for it alone
	srl	s4, s4, 3		; tiles
	beqz	s4, @@out
	nop
	; which ring tiles are on screen
	li	a0, MAP1
	jal	mark
	li	a1, MAP1N
	li	a0, MAP2
	jal	mark
	li	a1, MAP2N
	; next free run of s4 tiles
	lui	t9, hi(ring)
	lw	s5, lo(ring)(t9)
	addiu	t8, zero, RINGN		; tries
@@fit:
	addu	t0, s5, s4
	sltiu	t0, t0, RINGN+1
	bnez	t0, @@inside
	move	t1, zero
	move	s5, zero
@@inside:
	addiu	t8, t8, -1
	bltz	t8, @@take		; everything on screen: overwrite
	addu	t2, sp, s5
@@probe:
	addu	t3, t2, t1
	lbu	t3, S_USED(t3)
	addiu	t1, t1, 1
	bnez	t3, @@taken
	nop
	bne	t1, s4, @@probe
	nop
	b	@@take
	nop
@@taken:
	b	@@fit
	addu	s5, s5, t1
@@take:
	addu	t0, s5, s4
	sw	t0, lo(ring)(t9)
	move	s6, zero
@@upload:
	sltiu	t0, s5, RING1
	bnez	t0, @@first
	addiu	t1, s5, LO1		; map value
	addiu	t1, s5, LO2-RING1
@@first:
	bnez	t0, @@first2
	addiu	t2, s5, 0x61		; tile in the sheet, 32 per row
	addiu	t2, s5, 0xA7-RING1
@@first2:
	lui	t3, hi(tcodes)
	addiu	t3, t3, lo(tcodes)
	sll	t4, s6, 1
	addu	t3, t3, t4
	sh	t1, 0(t3)
	sh	zero, 2(t3)
	andi	t4, t2, 31
	sll	t4, t4, 1
	addiu	t4, t4, 960
	sh	t4, S_RECT(sp)
	srl	t4, t2, 5
	sll	t4, t4, 3
	sh	t4, S_RECT+2(sp)
	addiu	t4, zero, 2
	sh	t4, S_RECT+4(sp)
	addiu	t4, zero, 8
	sh	t4, S_RECT+6(sp)
	addiu	a0, sp, S_RECT
	sll	a1, s6, 5
	addu	a1, a1, sp
	jal	LOADIMAGE
	addiu	a1, a1, S_PIX
	addiu	s6, s6, 1
	bne	s6, s4, @@upload
	addiu	s5, s5, 1
	jal	DRAWSYNC
	move	a0, zero
@@out:
	move	v0, s4
	lw	ra, S_REGS(sp)
	lw	s0, S_REGS+4(sp)
	lw	s1, S_REGS+8(sp)
	lw	s2, S_REGS+12(sp)
	lw	s3, S_REGS+16(sp)
	lw	s4, S_REGS+20(sp)
	lw	s5, S_REGS+24(sp)
	lw	s6, S_REGS+28(sp)
	jr	ra
	addiu	sp, sp, FRAME

letter:				; a0 = letter; draws at pen s2 (colour 15, shadow 1), advances; uses the caller's frame
	addiu	a0, a0, -0x20
	sltiu	t0, a0, 95
	beqz	t0, @@ret
	sll	t0, a0, 3
	lui	t1, hi(sfont)
	addiu	t1, t1, lo(sfont)
	addu	t1, t1, t0
	lbu	t0, 0(t1)
	nop
	andi	t0, t0, 7		; advance
	addu	t9, s2, t0
	sltiu	t2, t9, 74		; 72 px and a shadow column
	beqz	t2, @@ret
	move	t2, zero		; row
@@row:
	addu	t3, t1, t2
	lbu	t3, 0(t3)
	move	t4, s2			; x
	andi	t3, t3, 0xF8
@@pixel:
	beqz	t3, @@rowend
	andi	t5, t3, 0x80
	beqz	t5, @@next
	addiu	t6, zero, 15
	addiu	t8, zero, 2		; the pixel, then its shadow
	move	t7, t4
@@put:
	srl	t5, t7, 3
	sll	t5, t5, 5
	addu	t5, t5, sp
	sll	v0, t2, 2
	addu	t5, t5, v0
	andi	v0, t7, 7
	sll	v0, v0, 2
	sllv	v0, t6, v0
	lw	v1, S_PIX(t5)
	addiu	t8, t8, -1
	or	v1, v1, v0
	sw	v1, S_PIX(t5)
	addiu	t6, zero, 1
	bnez	t8, @@put
	addiu	t7, t7, 1
	move	s4, t9
@@next:
	sll	t3, t3, 1
	andi	t3, t3, 0xFF
	b	@@pixel
	addiu	t4, t4, 1
@@rowend:
	addiu	t2, t2, 1
	sltiu	t5, t2, 8
	bnez	t5, @@row
	nop
	move	s2, t9
@@ret:
	jr	ra
	nop

mark:				; a0 = tile map, a1 = halfwords: flag the ring tiles it shows
	beqz	a1, @@ret
	nop
@@loop:
	lhu	t0, 0(a0)
	addiu	a0, a0, 2
	addiu	t1, t0, -LO1
	sltiu	t2, t1, RING1
	bnez	t2, @@hit
	addiu	a1, a1, -1
	addiu	t1, t0, -LO2
	sltiu	t2, t1, RINGN-RING1
	beqz	t2, @@miss
	addiu	t1, t1, RING1
@@hit:
	addu	t1, t1, sp
	addiu	t2, zero, 1
	sb	t2, S_USED(t1)
@@miss:
	bnez	a1, @@loop
	nop
@@ret:
	jr	ra
	nop
	.align	4
ring:	.word	0
tcodes:	.fill	20, 0
cave2_end:
.if cave2_end > CAVE2 + 920
	.error "second cave overflow"
.endif

; ---- hooks, in the third unused function
.org CAVE3
.if KOUSEI
conv_hook:			; name -> tile codes (a0 name, a1 out, a2 words): English passes through as letter pairs
	lhu	t0, 0(a0)
	move	t1, a2
	srl	t2, t0, 15
	bnez	t2, @@kana
	sltiu	t2, t0, 0x2020
	bnez	t2, @@kana
@@copy:
	lhu	t0, 0(a0)
	addiu	a0, a0, 2
	srl	t2, t0, 12
	addiu	t2, t2, -15
	beqz	t2, @@pad
	nop
	sh	t0, 0(a1)
	addiu	a1, a1, 2
	addiu	t1, t1, -1
	bnez	t1, @@copy
	nop
@@pad:
	addu	t1, t1, a2		; the caller's buffer holds two codes per kana
@@zero:
	sh	zero, 0(a1)
	addiu	t1, t1, -1
	bgtz	t1, @@zero
	addiu	a1, a1, 2
	jr	ra
	nop
@@kana:
	move	a3, a1
	j	CONV+8
	move	t1, zero

draw1_hook:			; the two "write codes into a tile map" routines: a2 = letter pairs -> tile codes
	lui	t7, hi(DRAW1+8)
	b	draw_hook
	addiu	t7, t7, lo(DRAW1+8)
draw2_hook:
	lui	t7, hi(DRAW2+8)
	addiu	t7, t7, lo(DRAW2+8)
draw_hook:
	lhu	t0, 0(a2)
	nop
	srl	t1, t0, 13
	beqz	t1, @@tiles
	srl	t1, t0, 15
	bnez	t1, @@tiles
	nop
	addiu	sp, sp, -0x28
	sw	ra, 0x10(sp)
	sw	a0, 0x14(sp)
	sw	a1, 0x18(sp)
	sw	a3, 0x1C(sp)
	sw	t7, 0x20(sp)
	move	a0, a2
	jal	small
	addiu	a1, zero, 14
	lui	a2, hi(tcodes)
	addiu	a2, a2, lo(tcodes)
	bnez	v0, @@some
	nop
	sh	zero, 0(a2)
@@some:
	lw	ra, 0x10(sp)
	lw	a0, 0x14(sp)
	lw	a1, 0x18(sp)
	lw	a3, 0x1C(sp)
	lw	t7, 0x20(sp)
	addiu	sp, sp, 0x28
@@tiles:
	lhu	t6, 0x10(sp)
	jr	t7
	sll	a3, a3, 16
.else
conv_hook:			; a0 = table, a1 = number -> OUTROW (marks above the letters, 10) and OUTROW+20 (letters, 10)
	addiu	sp, sp, -0x40
	sw	ra, 0x38(sp)
	sw	a0, 0x30(sp)
	sw	a1, 0x34(sp)
	sw	s0, 0x3C(sp)
	move	s0, zero
@@read:
	lw	a0, 0x30(sp)
	lw	a1, 0x34(sp)
	jal	GETCHAR
	move	a2, s0
	sll	t0, s0, 1
	addu	t0, t0, sp
	sh	v0, 0x10(t0)
	andi	v0, v0, 0xFFFF
	ori	t0, zero, 0xF000
	sltu	t0, v0, t0
	beqz	t0, @@got
	addiu	s0, s0, 1
	sltiu	t0, s0, 10
	bnez	t0, @@read
	nop
@@got:
	lhu	t0, 0x10(sp)
	lw	a0, 0x30(sp)
	srl	t1, t0, 13
	beqz	t1, conv_kana
	srl	t1, t0, 15
	bnez	t1, conv_kana
	lw	a1, 0x34(sp)
	addiu	a0, sp, 0x10
	jal	small
	move	a1, s0
fill_row:
	li	t0, OUTROW
	addiu	t1, zero, 20
@@zero:
	sh	zero, 0(t0)
	addiu	t1, t1, -1
	bnez	t1, @@zero
	addiu	t0, t0, 2
	li	t0, OUTROW+20
	li	t1, tcodes
@@copy:
	beqz	v0, @@done
	lhu	t2, 0(t1)
	addiu	t1, t1, 2
	sh	t2, 0(t0)
	addiu	t0, t0, 2
	b	@@copy
	addiu	v0, v0, -1
@@done:
	lw	ra, 0x38(sp)
	lw	s0, 0x3C(sp)
	jr	ra
	addiu	sp, sp, 0x40
conv_kana:
	lw	ra, 0x38(sp)
	lw	s0, 0x3C(sp)
	addiu	sp, sp, 0x40
	addiu	sp, sp, -0x38
	j	CONV+8
	sw	ra, 0x34(sp)
.if HORSE
horse_hook:			; KEIBA: a0 = horse number -> OUTROW, as conv_hook
	sll	t0, a0, 16
	srl	t1, t0, 12		; 20 bytes a name
	srl	t0, t0, 14
	addu	t0, t0, t1
	li	t1, HORSES
	addu	t2, t0, t1
	lhu	t1, 0(t2)
	nop
	srl	t1, t1, 15
	bnez	t1, @@kana
	move	a1, zero
	move	a0, t2
	addiu	sp, sp, -0x40
	sw	ra, 0x38(sp)
	sw	s0, 0x3C(sp)
	jal	small
	addiu	a1, zero, 9
	j	fill_row
	nop
@@kana:
	j	HORSE+8
	lui	t0, 0x8006
.endif
.if NAMEEND
; Name entry stores one letter per cell ("C ", "a ", ...). Once the name is confirmed (v0 = 1), pack it into letter pairs;
; the rest is blank cells (0x8140), where every reader of the name stops. An odd name gets its blank in front, so that text
; can put a comma or "!" right after it.
name_hook:
	addiu	t0, zero, 1
	bne	v0, t0, @@out
	nop
	li	t0, HERO
	move	t1, t0
	addiu	t2, zero, 7
	move	t6, zero
@@count:			; t6 = number of letters
	lhu	t3, 0(t0)
	addiu	t2, t2, -1
	srl	t3, t3, 15
	xori	t3, t3, 1
	addu	t6, t6, t3
	bnez	t2, @@count
	addiu	t0, t0, 2
	andi	t6, t6, 1
	sll	t6, t6, 1
	subu	t0, t1, t6		; odd: start one cell early, that cell counts as blank
	addiu	t2, zero, 4
@@pair:
	lhu	t3, 0(t0)
	lhu	t4, 2(t0)
	beqz	t6, @@even
	nop
	ori	t3, zero, 0x8140
	move	t6, zero
@@even:
	srl	t5, t3, 15
	beqz	t5, @@one
	srl	t3, t3, 8
	addiu	t3, zero, 0x20
@@one:
	srl	t5, t4, 15
	beqz	t5, @@two
	srl	t4, t4, 8
	addiu	t4, zero, 0x20
@@two:
	sll	t3, t3, 8
	or	t3, t3, t4
	addiu	t4, zero, 0x2020
	bne	t3, t4, @@store
	addiu	t2, t2, -1
	ori	t3, zero, 0x8140
@@store:
	sh	t3, 0(t1)
	addiu	t0, t0, 4
	bnez	t2, @@pair
	addiu	t1, t1, 2
	ori	t3, zero, 0x8140
	sh	t3, 0(t1)
	sh	t3, 2(t1)
	sh	t3, 4(t1)
@@out:
	jr	ra
	nop
.endif
.endif
cave3_end:
.if cave3_end > CAVE3 + 668
	.error "third cave overflow"
.endif

.org CONV
	j	conv_hook
	nop
.if HORSE
.org HORSE
	j	horse_hook
	nop
.endif
.if NAMEEND
.org NAMEEND
	j	name_hook
	nop
.endif
.if KOUSEI
.org 0x8004869C			; status screen: "LV" written over the end of the merit label
	nop
.org DRAW1
	j	draw1_hook
	nop
.org DRAW2
	j	draw2_hook
	nop
.endif
