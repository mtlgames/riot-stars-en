; English letters in the dialogue/menu font. The game draws one 16x15 BIOS glyph per 16-bit code; a code below 0x8000 is
; two ASCII letters (first letter in the high byte) drawn as two 8x15 halves of that cell.
; Assembled once per EXE by tools/insert.py with -equ: EXE, KROM (Krom2RawAdd), CALL1, CALL2 (its call sites), CAVE.
.psx
.open EXE, 0x8000F800

.org CALL1
	jal	glyph
.org CALL2
	jal	glyph

.org CAVE
glyph:				; a0 = code -> v0 = 15 rows of 2 bytes, like Krom2RawAdd
	andi	t0, a0, 0x8000
	bnez	t0, @@kanji
	srl	t1, a0, 8		; first letter
	andi	t2, a0, 0xFF		; second letter
	sltiu	t0, t1, 0x20
	bnez	t0, @@kanji
	sltiu	t0, t2, 0x20
	bnez	t0, @@kanji
	addiu	t1, t1, -0x20
	addiu	t2, t2, -0x20
	sll	t3, t1, 4		; *15
	subu	t1, t3, t1
	sll	t3, t2, 4
	subu	t2, t3, t2
	lui	t3, hi(font)
	addiu	t3, t3, lo(font)
	addu	t1, t1, t3
	addu	t2, t2, t3
	lui	v0, hi(cell)
	addiu	v0, v0, lo(cell)
	move	t3, v0
	addiu	t4, zero, 15
@@row:
	lbu	t5, 0(t1)
	lbu	t6, 0(t2)
	addiu	t1, t1, 1
	sb	t5, 0(t3)
	sb	t6, 1(t3)
	addiu	t2, t2, 1
	addiu	t4, t4, -1
	bnez	t4, @@row
	addiu	t3, t3, 2
	jr	ra
	nop
@@kanji:
	j	KROM
	nop
	.align	4
cell:	.fill	32, 0
font:	.incbin	FONTBIN
sfont:	.incbin	SFONTBIN		; small.asm: 8 bytes per letter, 5 pixels per row, advance in the low bits of row 0
	.align	4
cave_end:
.if cave_end > CAVE + CAVESIZE
	.error "code cave overflow"
.endif
.include "small.asm"
.close
