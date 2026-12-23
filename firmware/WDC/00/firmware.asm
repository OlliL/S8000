        org     00000h

        jp      l001ah

        defb    0ffh,0ffh,0ffh,0ffh,0ffh,0ffh,0ffh,0ffh
        defb    0ffh,0ffh,0ffh,0ffh,0ffh

l0010h:
        defw    l11bdh
        defw    l11dch

l0014h:
        defw    l11fbh
        defw    l1204h

l0018h:
        defw    l1293h

l001ah:
        ld      sp,041ffh
        call    l014ah

l0020h:
        ld      sp,041ffh

l0023h:
        in      a,(021h)
        cpl
        and     010h
        jr      nz,l0033h
        ld      a,(0733bh)
        or      a
        jr      z,l0023h
        jp      l00e8h

l0033h:
        in      a,(060h)
        ld      b,a
        and     01fh
        ld      c,a
        cp      001h
        jr      z,l0042h
        cp      002h
        jp      nz,l00e2h

l0042h:
        in      a,(061h)
        ld      hl,0733ch
        cp      (hl)
        jp      nz,l00e2h
        in      a,(063h)
        cp      (ix+4)
        jp      nz,l00e2h
        in      a,(064h)
        cp      (ix+5)
        jp      nz,l00e2h
        ld      (ix+1),b
        in      a,(062h)
        ld      (ix+3),a
        in      a,(065h)
        cp      018h
        jp      nc,l01f6h
        ld      (04204h),a
        ld      (ix+6),a
        exx
        xor     a
        in      a,(06bh)
        ld      (ix+12),a
        rra
        ld      d,a
        in      a,(06ah)
        ld      (ix+11),a
        rra
        ld      e,a
        ld      (0422eh),de
        in      a,(06ch)
        ld      (ix+13),a
        out     (030h),a
        ld      a,(ix+18)
        ld      (ix+19),a
        in      a,(068h)
        ld      (ix+9),a
        ld      c,a
        in      a,(069h)
        ld      (ix+10),a
        ld      b,a
        ld      a,091h
        out     (070h),a
        xor     a
        cp      c
        jr      nz,l00d1h
        inc     a
        cp      b
        jr      nz,l00d1h
        ld      (ix+24),c
        ld      (ix+25),b

l00afh:
        xor     a
        ld      (0420ch),a
        ld      a,b
        or      c
        jr      z,l00deh
        exx
        ld      hl,l0020h
        push    hl
        ld      a,c
        cp      001h
        jp      z,l030dh
        ld      a,(ix+17)
        cp      003h
        jp      nz,l038dh
        ld      b,001h
        ld      c,004h
        jp      l04bbh

l00d1h:
        exx
        call    l0d83h
        exx
        ld      c,(ix+24)
        ld      b,(ix+25)
        jr      l00afh

l00deh:
        exx
        jp      l04a4h

l00e2h:
        call    l00eeh
        call    nz,l0145h

l00e8h:
        call    l01bah
        jp      l0020h

l00eeh:
        ld      hl,073a8h
        in      a,(060h)
        and     01fh
        cp      000h
        jr      z,l0126h
        cp      00ch
        jp      z,l0126h
        in      a,(061h)
        cp      004h
        jp      m,l0115h
        in      a,(060h)
        and     020h
        call    l0145h
        ld      e,00fh
        ld      b,008h
        call    nz,l04f0h
        xor     a
        ret

l0115h:
        ld      de,l0042h
        ld      b,a
        ld      a,001h
        inc     b

l011ch:
        dec     b
        jr      z,l0123h
        add     a,a
        add     hl,de
        jr      l011ch

l0123h:
        ld      b,a
        jr      l0128h

l0126h:
        ld      b,001h

l0128h:
        ld      a,(hl)
        cp      000h
        ret     nz
        ld      a,(0733bh)
        or      b
        ld      (0733bh),a
        ld      a,001h
        ld      (hl),a
        inc     hl
        ld      c,05fh
        ld      b,00fh

l013bh:
        inc     c
        ini
        jr      nz,l013bh
        ld      a,091h
        out     (070h),a
        ret

l0145h:
        ld      a,092h
        out     (070h),a
        ret

l014ah:
        ld      a,001h
        ld      (07339h),a
        ld      hl,l0010h
        ld      a,h
        ld      i,a
        call    l11a7h
        ld      hl,l0018h
        call    l1274h
        call    l0be4h
        call    l0fbdh
        ld      a,004h
        out     (020h),a
        ld      a,091h
        out     (070h),a
        im      2
        ei
        ld      hl,0003ch

l0172h:
        call    l125ch

l0175h:
        ld      a,(0420ah)
        or      a
        jp      z,l0175h
        xor     a
        ld      (0420ah),a
        dec     hl
        ld      a,h
        or      l
        jp      nz,l0172h
        call    l126dh
        ld      a,004h
        push    af

l018ch:
        pop     af
        dec     a
        jp      m,l01b0h
        push    af
        ld      ix,073a8h
        ld      (ix+2),a
        ld      a,044h
        ld      (ix+1),a
        call    l0488h
        ld      a,c
        cp      000h
        jr      nz,l018ch
        ld      a,052h
        ld      (ix+1),a
        call    l0730h
        jr      l018ch

l01b0h:
        ld      a,001h
        ld      (073a3h),a
        xor     a
        ld      (07339h),a
        ret

l01bah:
        ld      ix,(073a5h)
        ld      de,l0042h
        add     ix,de
        ld      (073a5h),ix
        ld      a,(ix+0)
        xor     0ffh
        jr      nz,l01d6h
        ld      ix,073a8h
        ld      (073a5h),ix

l01d6h:
        ld      a,(ix+0)
        cp      000h
        ret     z
        ld      a,0ffh
        ld      (0733ch),a
        ld      a,(ix+0)
        cp      005h
        jp      nc,l01f6h
        ld      hl,l0867h
        rlca
        ld      c,a
        ld      b,000h
        add     hl,bc
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        jp      (hl)

l01f6h:
        ld      b,008h
        ld      c,000h
        jp      l04bbh

l01fdh:
        ret

l01feh:
        ld      a,(ix+18)
        ld      (ix+19),a

l0204h:
        ld      hl,l086fh
        ld      a,(ix+1)
        and     01fh
        cp      016h
        jp      nc,l01f6h
        rlca
        ld      c,a
        ld      b,000h
        add     hl,bc
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        jp      (hl)

l021bh:
        ld      a,(ix+20)
        dec     a
        ld      (ix+20),a
        jp      nz,l0204h
        ld      (ix+20),006h
        ld      a,(ix+19)
        call    l0715h
        ld      (ix+19),a
        cp      (ix+18)
        jp      z,l0386h
        jp      l0204h

l023bh:
        jp      l0204h

l023eh:
        push    ix
        ld      a,(ix+2)
        call    l08a8h
        pop     ix
        jp      nc,l0552h
        jr      z,l0255h
        cp      001h
        jp      z,l0557h
        jp      l0561h

l0255h:
        call    l0e3ah
        xor     a
        or      b
        jp      z,l04a4h
        ld      c,003h
        ld      b,001h
        jp      l04bbh

l0264h:
        jp      l04a4h

        ld      a,(ix+2)
        call    l0be0h
        ld      hl,(04202h)
        ld      (ix+21),h
        ld      (ix+22),l
        jp      nc,l0552h
        jp      z,l04a4h
        cp      000h
        jp      z,l055ch
        cp      001h
        jp      z,l0557h
        cp      002h
        jp      z,l0561h
        ld      c,002h
        jp      l0598h

l0290h:
        jp      l04a4h

        call    l0d63h
        jp      nc,l01f6h
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        ld      a,(ix+3)
        ld      (04201h),a
        ld      a,(ix+4)
        ld      l,a
        ld      a,(ix+5)
        ld      h,a
        ld      (04202h),hl
        call    l0617h
        jp      nc,l0552h
        call    l0e5eh
        jp      nc,l0552h
        call    l0be0h
        jp      nc,l0552h
        jr      z,l02d6h
        cp      001h
        jp      z,l0557h
        cp      002h
        jp      z,l0561h
        ld      c,002h
        jp      l0598h

l02d6h:
        jp      l04a4h

l02d9h:
        ld      a,(ix+9)
        or      (ix+10)
        jp      z,l04a4h
        call    l0d63h
        jp      nc,l01f6h
        call    l0d83h
        ld      a,000h
        ld      (0420ch),a
        ld      a,(ix+13)
        out     (030h),a
        call    l05f5h
        jp      nc,l0552h
        ld      e,(ix+11)
        ld      d,(ix+12)
        ld      c,(ix+24)
        ld      b,(ix+25)
        xor     a
        rr      d
        rr      e
        exx

l030dh:
        call    l0f60h
        ld      a,(ix+6)
        ld      (04204h),a
        call    l0edch
        jp      nc,l0552h
        jr      z,l0329h
        or      a
        jp      z,l0557h
        inc     a
        jp      z,l0561h
        jp      l056eh

l0329h:
        ld      hl,0211fh
        ld      c,(ix+24)
        ld      b,(ix+25)
        call    l0d56h
        call    l0f96h
        jp      nc,l0552h
        jp      nz,l0557h
        ld      a,(0420ch)
        or      a
        jp      nz,l035eh
        exx
        ld      hl,02123h
        call    l100dh
        jp      nc,l0552h
        call    l0da9h
        jp      nz,l02d9h
        ld      a,(ix+2)
        ld      (0733ch),a
        jp      l04a4h

l035eh:
        ld      a,(ix+1)
        and     040h
        jp      nz,l0386h
        ld      a,(ix+0)
        cp      002h
        jr      nz,l0373h
        ld      a,020h
        ld      (ix+23),a
        ret

l0373h:
        ld      a,(0733bh)
        or      080h
        ld      (0733bh),a
        ld      a,002h
        ld      (ix+0),a
        ld      a,006h
        ld      (ix+20),a
        ret

l0386h:
        ld      b,001h
        ld      c,020h
        jp      l04bbh

l038dh:
        ld      a,(ix+3)
        call    l0f6ch
        exx
        ld      hl,02123h
        call    l1067h
        jr      l03e5h

l039ch:
        ld      a,(ix+9)
        or      (ix+10)
        jp      z,l04a4h
        call    l0d63h
        jp      nc,l01f6h
        ld      a,(ix+17)
        cp      003h
        jp      nz,l03bah
        ld      b,001h
        ld      c,004h
        jp      l04bbh

l03bah:
        call    l05f5h
        jp      nc,l0552h
        call    l0d83h
        ld      a,(ix+13)
        out     (030h),a
        ld      hl,02123h
        ld      e,(ix+11)
        ld      d,(ix+12)
        xor     a
        rr      d
        rr      e
        ld      c,(ix+24)
        ld      b,(ix+25)
        call    l1067h
        ld      a,(ix+3)
        call    l0f6ch

l03e5h:
        ld      a,(ix+6)
        ld      (04204h),a
        ld      iy,0423eh
        ld      b,(ix+25)
        ld      c,(ix+24)
        xor     a
        or      c
        jr      z,l03fah
        inc     b

l03fah:
        ld      a,b
        call    l0cf6h
        ld      a,(04204h)
        call    l0edch
        jp      nc,l0552h
        jr      z,l0414h
        or      a
        jp      z,l0557h
        inc     a
        jp      z,l0561h
        jp      l056eh

l0414h:
        ld      hl,0211fh
        ld      c,(ix+24)
        ld      b,(ix+25)
        call    l0d56h
        call    l0f7dh
        jp      nc,l0552h
        jp      nz,l0557h
        call    l0da9h
        jp      nz,l039ch
        ld      a,(ix+2)
        ld      (0733ch),a
        jp      l04a4h

l0438h:
        ld      a,(ix+13)
        out     (030h),a
        ld      a,000h
        ld      (ix+28),a
        ld      (ix+29),a
        ld      (ix+30),a
        ld      (ix+31),a
        ld      a,(ix+2)
        call    l0e55h
        jr      nc,l0458h
        call    l0fa8h
        jr      c,l0460h

l0458h:
        ld      b,010h
        jr      l0462h

        ld      b,040h
        jr      l0462h

l0460h:
        ld      b,000h

l0462h:
        ld      a,b
        or      (ix+32)
        ld      (ix+32),a
        push    ix
        pop     hl
        ld      de,0001ch
        add     hl,de
        rr      h
        rr      l
        ld      e,(ix+11)
        ld      d,(ix+12)
        xor     a
        rr      d
        rr      e
        ld      bc,00003h
        call    l100dh
        jp      l04a4h

l0488h:
        call    l0e3ah
        xor     a
        ld      (ix+21),a
        ld      (ix+22),a
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0e80h
        call    l0e90h
        jp      l04a4h

l04a4h:
        ld      a,(ix+0)
        cp      003h
        jr      z,l04afh
        cp      002h
        jr      nz,l04b7h

l04afh:
        ld      b,004h
        ld      c,(ix+23)
        jp      l04bbh

l04b7h:
        ld      b,000h
        ld      c,000h

l04bbh:
        ld      a,000h
        ld      (ix+0),a
        ld      d,(ix+2)
        ld      e,d
        inc     d
        ld      a,001h

l04c7h:
        dec     d
        jr      z,l04cdh
        add     a,a
        jr      l04c7h

l04cdh:
        cpl
        ld      d,a
        ld      a,(0733bh)
        and     d
        and     00fh
        ld      (0733bh),a
        ld      a,(07339h)
        or      a
        ret     nz
        call    l052eh
        jr      z,l04e9h
        ld      (ix+32),c
        xor     a
        ld      (ix+33),a

l04e9h:
        ld      a,(ix+1)
        and     020h
        jr      z,l0523h

l04f0h:
        in      a,(021h)
        and     020h
        jr      nz,l04f0h
        ld      a,e
        add     a,a
        add     a,a
        add     a,a
        add     a,a
        or      b
        ld      b,a
        out     (041h),a
        in      a,(021h)
        and     020h
        jr      nz,l0523h
        call    l125ch

l0508h:
        ld      a,b
        out     (041h),a
        in      a,(021h)
        and     020h
        jr      nz,l0520h
        ld      a,(0420ah)
        or      a
        jr      z,l0508h
        ld      a,010h
        or      (ix+32)
        ld      c,a
        ld      (ix+32),a

l0520h:
        call    l126dh

l0523h:
        xor     a
        or      c
        jr      z,l0529h
        ld      a,004h

l0529h:
        or      099h
        out     (070h),a
        ret

l052eh:
        ld      a,c
        cp      009h
        jr      z,l0541h
        cp      021h
        jr      z,l0548h
        cp      003h
        ret     nz
        ld      a,001h
        ld      (ix+33),a
        jr      l054dh

l0541h:
        ld      a,004h
        ld      (ix+33),a
        jr      l054dh

l0548h:
        ld      a,002h
        ld      (ix+33),a

l054dh:
        xor     a
        ld      (ix+32),a
        ret

l0552h:
        ld      c,010h
        jp      l0598h

l0557h:
        ld      c,080h
        jp      l0598h

l055ch:
        ld      c,040h
        jp      l0598h

l0561h:
        ld      a,(ix+0)
        cp      002h
        jp      z,l035eh
        ld      c,008h
        jp      l0598h

l056eh:
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0a22h
        jp      nc,l0552h
        jr      nz,l0587h
        call    l0a73h
        ld      c,009h
        jp      l0598h

l0587h:
        cp      001h
        jp      z,l0557h
        cp      002h
        jp      z,l0561h
        ld      b,001h
        ld      c,009h
        jp      l04bbh

l0598h:
        ld      b,001h
        ld      (ix+23),c
        ld      a,(ix+1)
        and     040h
        jp      nz,l04bbh
        ld      a,(ix+0)
        cp      003h
        jp      z,l04bbh
        ld      (ix+26),a
        ld      a,003h
        ld      (ix+0),a
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0e80h
        call    l0e90h
        xor     a
        ld      (ix+21),a
        ld      (ix+22),a
        ld      a,(0733bh)
        or      080h
        ld      (0733bh),a
        ld      a,(ix+26)
        cp      002h
        ret     nz
        ld      (ix+0),a
        ret

l05ddh:
        call    l0d6fh
        jp      nc,l01f6h
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0605h
        jp      nc,l0552h
        jp      l04a4h

l05f5h:
        ld      a,(ix+2)
        call    l0e55h
        ret     nc
        ld      a,(ix+1)
        and     080h
        xor     080h
        scf
        ret     z

l0605h:
        ld      e,(ix+4)
        ld      d,(ix+5)
        ld      (0739bh),de
        ld      (04202h),de
        ex      de,hl
        call    l0e0ah

l0617h:
        ex      de,hl
        ld      h,(ix+21)
        ld      l,(ix+22)
        xor     a
        sbc     hl,de
        jr      nc,l0630h
        push    de
        ex      de,hl
        ld      d,(ix+21)
        ld      e,(ix+22)
        xor     a
        inc     a
        sbc     hl,de
        pop     de

l0630h:
        ld      b,a
        ld      a,h
        or      l
        ld      a,b
        jr      z,l0640h
        ld      (ix+21),d
        ld      (ix+22),e
        call    l0eabh
        ret     nc

l0640h:
        xor     a
        scf
        ret

l0643h:
        ld      a,(ix+3)
        ld      (ix+18),a
        jp      l04a4h

l064ch:
        jp      l04a4h

l064fh:
        jp      l04a4h

l0652h:
        jp      l04bbh

l0655h:
        call    l0d63h
        jp      nc,l01f6h
        ld      a,000h
        ld      (0420ch),a
        call    l05f5h
        jp      nc,l0552h
        ld      a,(ix+13)
        out     (030h),a
        call    l0e5eh
        jp      nc,l0552h
        call    l0f60h
        ld      a,(ix+6)
        ld      (04204h),a
        call    l121dh
        jp      nz,l0561h
        ld      hl,0211fh
        ld      bc,00105h
        call    l0f96h
        jp      nc,l0552h
        jp      nz,l0557h
        ld      hl,0443eh
        ld      de,04448h
        ld      bc,0000ah
        ldir
        ld      hl,0211fh
        ld      e,(ix+11)
        ld      d,(ix+12)
        ld      bc,00105h
        xor     a
        rr      d
        rr      e
        call    l100dh
        jp      nc,l0552h
        ld      a,(0420ch)
        or      a
        jp      nz,l035eh
        jp      l04a4h

l06bbh:
        ld      a,(ix+6)
        out     (040h),a
        jp      l04a4h

l06c3h:
        ld      a,(ix+13)
        ld      (00030h),a
        push    ix
        pop     hl
        ld      bc,00022h
        add     hl,bc
        xor     a
        rr      h
        rr      l
        ld      e,(ix+11)
        ld      d,(ix+12)
        xor     a
        rr      d
        rr      e
        call    l100dh
        jp      l04a4h

l06e6h:
        ld      a,000h
        ld      (073c9h),a
        ld      (0740bh),a
        ld      (0744dh),a
        ld      (0748fh),a
        jp      l04a4h

l06f7h:
        xor     a
        ld      (073a3h),a
        ld      h,(ix+21)
        ld      l,(ix+22)
        ld      (ix+5),h
        ld      (ix+4),l
        jp      l04a4h

l070ah:
        ld      a,001h
        ld      (073a3h),a
        call    l0e3ah
        jp      l04a4h

l0715h:
        ld      hl,l0863h
        ld      b,a

l0719h:
        ld      a,(hl)
        inc     hl
        cp      b
        jp      z,l0727h
        xor     0ffh
        jp      nz,l0719h
        scf
        ccf
        ret

l0727h:
        ld      a,(hl)
        cp      0ffh
        scf
        ret     nz
        ld      a,(l0863h)
        ret

l0730h:
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0a22h
        jp      nc,l0552h
        jr      nz,l0751h
        ld      a,(ix+2)
        call    l0a73h
        call    l0e3ah
        ld      c,000h
        ld      b,000h
        jp      l04bbh

l0751h:
        cp      001h
        jp      z,l0557h
        cp      002h
        jp      z,l0561h
        ld      c,021h
        jp      l0598h

l0760h:
        ld      a,(ix+2)
        call    l0e55h
        jp      nc,l0552h
        call    l0a92h
        ld      hl,00000h
        ld      (0739bh),hl
        inc     hl
        ld      (04202h),hl
        call    l0ab4h
        xor     a
        ld      (073a2h),a
        ld      (073a1h),a

l0780h:
        ld      hl,(04202h)
        ld      de,0025dh
        xor     a
        sbc     hl,de
        jp      nc,l0846h
        xor     a
        ld      (04204h),a
        ld      (04201h),a
        ld      hl,(04202h)
        call    l0617h
        jp      nc,l0552h
        call    l0e5eh
        jp      nc,l0552h
        ld      a,(073a1h)
        cp      004h
        jr      nc,l07fbh

l07a9h:
        ld      a,(04201h)
        call    l0f6ch
        ld      hl,0423eh
        ld      iy,l0899h
        call    l0cc4h
        xor     a
        ld      (0420ch),a
        ld      a,(04204h)
        call    l121dh
        jp      nz,l0561h
        ld      hl,0211fh
        ld      bc,00105h
        call    l0f96h
        jp      nc,l0552h
        jp      nz,l0557h
        ld      a,(0420ch)
        or      a
        jr      z,l0800h
        ld      a,(04204h)
        inc     a
        ld      (04204h),a
        cp      018h
        jr      nz,l07a9h
        xor     a
        ld      (04204h),a
        ld      a,(04201h)
        and     007h
        inc     a
        ld      (04201h),a
        cp      003h
        jr      nz,l07a9h
        xor     a
        ld      (04201h),a

l07fbh:
        ld      c,003h
        jp      l0598h

l0800h:
        ld      a,(04242h)
        inc     a
        jr      z,l0830h
        ld      a,(073a2h)
        or      a
        jr      z,l081fh
        ld      hl,(0739bh)
        call    l0aa3h
        ex      de,hl
        ld      hl,(04202h)
        xor     a
        ld      (073a2h),a
        sbc     hl,de
        call    l0ab4h

l081fh:
        ld      hl,(0739bh)
        inc     hl
        ld      (0739bh),hl
        ld      hl,(04202h)
        inc     hl
        ld      (04202h),hl
        jp      l0780h

l0830h:
        ld      hl,(04202h)
        inc     hl
        ld      (04202h),hl
        ld      a,(073a1h)
        inc     a
        ld      (073a1h),a
        ld      a,001h
        ld      (073a2h),a
        jp      l0780h

l0846h:
        ld      hl,0025dh
        call    l0aa3h
        ld      a,(ix+2)
        call    l0a73h
        call    l09cfh
        jp      nc,l0552h
        jp      z,l04a4h
        cp      001h
        jp      z,l0557h
        jp      l0561h

l0863h:
        defb    000h,020h,040h,0ffh

l0867h:
        defw    l01fdh
        defw    l01feh
        defw    l021bh
        defw    l023bh

l086fh:
        defw    l04a4h
        defw    l02d9h
        defw    l039ch
        defw    l0438h
        defw    l0488h
        defw    l023eh
        defw    l05ddh
        defw    l0643h
        defw    l064ch
        defw    l064fh
        defw    l0652h
        defw    l0655h
        defw    l06bbh
        defw    l06c3h
        defw    l06e6h
        defw    l06f7h
        defw    l0290h
        defw    l0264h
        defw    l0730h
        defw    l0760h
        defw    l070ah

l0899h:
        defb    0aah,0aah,0aah

l089ch:
        defb    0ffh,0ffh,0ffh

l089fh:
        defb    06dh,0b6h,0dbh

l08a2h:
        defb    0b6h,0dbh,06dh

l08a5h:
        defb    0dbh,06dh,0b6h

l08a8h:
        call    l0e55h
        ret     nc
        call    l0e80h
        xor     a
        ld      (ix+21),a
        ld      (ix+22),a
        call    l0a92h
        xor     a
        ld      (04204h),a
        ld      (04201h),a
        ld      (073a2h),a
        ld      (073a1h),a
        ld      hl,00000h
        ld      (0739bh),hl
        inc     hl
        ld      (04202h),hl
        call    l0ab4h

l08d3h:
        ld      hl,(04202h)
        ld      de,0025dh
        xor     a
        sbc     hl,de
        jp      nc,l09a9h
        ld      hl,(04202h)
        call    l0617h
        ret     nc
        call    l0e5eh
        ret     nc
        ld      a,(073a1h)
        cp      004h
        jp      nc,l09a5h
        ld      iy,l0899h
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,00ah
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      iy,l089ch
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,00ah
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      iy,l089fh
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,006h
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      iy,l08a2h
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,006h
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      iy,l08a5h
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,006h
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      iy,l089fh
        call    l0ac0h
        ret     nc
        ret     nz
        ld      a,006h
        call    l09bfh
        ret     nc
        jr      nz,l0982h
        ld      a,(073a2h)
        or      a
        jr      z,l0971h
        ld      hl,(0739bh)
        call    l0aa3h
        ex      de,hl
        ld      hl,(04202h)
        xor     a
        ld      (073a2h),a
        sbc     hl,de
        call    l0ab4h

l0971h:
        ld      hl,(04202h)
        inc     hl
        ld      (04202h),hl
        ld      hl,(0739bh)
        inc     hl
        ld      (0739bh),hl
        jp      l08d3h

l0982h:
        push    af
        cp      003h
        jr      nc,l0989h
        pop     af
        ret

l0989h:
        pop     af
        call    l0b18h
        ret     nc
        ret     nz
        ld      hl,(04202h)
        inc     hl
        ld      (04202h),hl
        ld      a,(073a1h)
        inc     a
        ld      (073a1h),a
        ld      a,001h
        ld      (073a2h),a
        jp      l08d3h

l09a5h:
        ld      b,001h
        jr      l09bch

l09a9h:
        ld      hl,0025dh
        call    l0aa3h
        call    l09cfh
        ret     nc
        ret     nz
        ld      a,(ix+2)
        call    l0a73h
        ld      b,000h

l09bch:
        xor     a
        scf
        ret

l09bfh:
        ex      af,af'
        xor     a
        ld      (04201h),a
        call    l0b2ch
        ret     nc
        ret     nz
        ex      af,af'
        dec     a
        scf
        ret     z
        jr      l09bfh

l09cfh:
        xor     a
        ld      (04204h),a
        ld      (04201h),a
        ld      hl,00000h
        ld      (04202h),hl
        ld      (0739bh),hl
        call    l0617h
        ret     nc
        call    l0e5eh
        ret     nc
        call    l0ac0h
        ret     nc
        ret     nz
        xor     a
        jr      l09fah

l09efh:
        ld      a,(04201h)
        inc     a
        ld      (04201h),a
        cp      003h
        jr      nc,l0a1fh

l09fah:
        call    l0f6ch
        ld      a,(04204h)
        call    l121dh
        ld      a,002h
        scf
        ret     nz
        ld      iy,04652h
        ld      a,001h
        call    l0cf6h
        ld      hl,02329h
        ld      bc,00105h
        call    l0f7dh
        ret     nc
        ld      a,001h
        ret     nz
        jr      l09efh

l0a1fh:
        xor     a
        scf
        ret

l0a22h:
        xor     a
        ld      (04201h),a
        ld      (04204h),a
        ld      hl,00000h
        ld      (04202h),hl
        ld      (0739bh),hl
        call    l0617h
        ret     nc
        call    l0e5eh
        ret     nc
        xor     a
        jr      l0a4ch

l0a3dh:
        ld      a,(04201h)
        inc     a
        ld      (04201h),a
        cp      003h
        jr      c,l0a4ch
        or      003h
        scf
        ret

l0a4ch:
        call    l0f6ch
        xor     a
        ld      (0420ch),a
        ld      a,(04204h)
        call    l121dh
        ld      a,002h
        scf
        ret     nz
        ld      hl,02329h
        ld      bc,00105h
        call    l0f96h
        ret     nc
        ld      a,001h
        ret     nz
        ld      a,(0420ch)
        or      a
        jr      nz,l0a3dh
        xor     a
        scf
        ret

l0a73h:
        ld      hl,0734bh
        ld      bc,l0014h
        or      a
        inc     a

l0a7bh:
        dec     a
        jr      z,l0a81h
        add     hl,bc
        jr      l0a7bh

l0a81h:
        ld      a,001h
        ld      (073a3h),a
        ld      de,0465ch
        inc     c

l0a8ah:
        dec     c
        ret     z
        ld      a,(de)
        ld      (hl),a
        inc     hl
        inc     de
        jr      l0a8ah

l0a92h:
        ld      hl,04652h
        ld      iy,l0899h
        call    l0cc4h
        ld      hl,0465ch
        ld      (0739fh),hl
        ret

l0aa3h:
        ld      de,(0739fh)
        ld      a,h
        ld      (de),a
        inc     de
        ld      a,l
        ld      (de),a
        inc     de
        inc     de
        inc     de
        ld      (0739fh),de
        ret

l0ab4h:
        ld      de,(0739fh)
        inc     de
        inc     de
        ld      a,h
        ld      (de),a
        inc     de
        ld      a,l
        ld      (de),a
        ret

l0ac0h:
        xor     a
        ld      (04204h),a
        ld      (04201h),a
        ld      hl,0423eh
        call    l0cc4h
        ld      a,(04201h)

l0ad0h:
        call    l0f6ch

l0ad3h:
        ld      a,(04204h)
        call    l121dh
        ld      a,002h
        scf
        ret     nz

l0addh:
        ld      iy,0423eh
        ld      a,001h
        call    l0cf6h
        ld      hl,0211fh
        ld      bc,00105h
        call    l0f7dh
        ret     nc
        ld      a,001h
        ret     nz
        ld      a,(04204h)
        add     a,002h
        ld      (04204h),a
        cp      018h
        jr      c,l0addh
        cpl
        and     001h
        ld      (04204h),a
        jr      nz,l0ad3h
        ld      a,(04201h)
        inc     a
        ld      (04201h),a
        cp      003h
        jr      c,l0ad0h
        xor     a
        ld      (04201h),a
        ccf
        ret

l0b18h:
        ld      hl,(0739bh)
        push    hl
        ld      hl,0ffffh
        ld      (0739bh),hl
        call    l0ac0h
        pop     hl
        ret     nc
        ret     nz
        ld      (0739bh),hl
        ret

l0b2ch:
        xor     a
        ld      (0420ch),a
        ld      (04204h),a

l0b33h:
        ld      a,(04201h)
        call    l0f6ch

l0b39h:
        ld      a,(04204h)
        call    l121dh
        ld      a,002h
        scf
        ret     nz

l0b43h:
        ld      iy,0423eh
        ld      a,001h
        call    l0cf6h
        ld      hl,02224h
        ld      bc,00105h
        call    l0f96h
        ret     nc
        ld      a,001h
        ret     nz
        ld      de,0423eh
        ld      hl,04448h
        ld      bc,00006h
        call    l0cb7h
        ld      a,004h
        jr      nz,l0b96h
        ld      a,(04204h)
        add     a,002h
        ld      (04204h),a
        cp      018h
        jr      c,l0b43h
        cpl
        and     001h
        ld      (04204h),a
        jr      nz,l0b39h
        ld      a,(04201h)
        inc     a
        ld      (04201h),a
        and     007h
        cp      003h
        jr      c,l0b33h
        xor     a
        ld      (04201h),a
        ld      a,(0420ch)
        or      a
        ld      a,003h
        ccf
        ret

l0b96h:
        ret

        pop     af
        ret

        ld      a,(04204h)
        inc     a
        ld      (04204h),a
        cp      018h
        jr      c,l0bd9h
        xor     a
        ld      (04204h),a
        ld      a,(04201h)
        inc     a
        ld      (04201h),a
        and     007h
        cp      003h
        jr      c,l0bd3h
        xor     a
        ld      (04201h),a
        ld      hl,(04202h)
        inc     hl
        ld      (04202h),hl
        ld      de,00258h
        scf
        ccf
        ex      de,hl
        sbc     hl,de
        jr      z,l0bddh
        ex      de,hl
        call    l0617h
        ret     nc
        call    l0e5eh
        ret     nc

l0bd3h:
        ld      a,(04201h)
        call    l0f6ch

l0bd9h:
        or      001h
        scf
        ret

l0bddh:
        xor     a
        scf
        ret

l0be0h:
        xor     a
        scf
        jr      l0bddh

l0be4h:
        ld      hl,073a8h
        ld      bc,00108h

l0beah:
        xor     a
        ld      (hl),a
        inc     hl
        dec     bc
        ld      a,b
        or      c
        jp      nz,l0beah
        ld      a,001h
        ld      (0420eh),a
        ld      (073a3h),a
        ld      a,0ffh
        ld      (04200h),a
        ld      (074b0h),a
        ld      hl,l0c7bh
        ld      de,0420fh
        ld      bc,0002eh
        ldir
        ld      hl,l0ca9h
        ld      de,0733dh
        ld      bc,0000eh
        ldir
        ld      a,000h
        ld      (073a8h),a
        ld      (073eah),a
        ld      (0742ch),a
        ld      (0746eh),a
        ld      hl,073a8h
        ld      (073a5h),hl
        ld      a,000h
        ld      (073bah),a
        ld      (073fch),a
        ld      (0743eh),a
        ld      (07480h),a
        ld      (073b9h),a
        ld      (073fbh),a
        ld      (0743dh),a
        ld      (0747fh),a
        ld      (0733bh),a
        dec     a
        ld      (073bdh),a
        ld      (073ffh),a
        ld      (07441h),a
        ld      (07483h),a
        ld      (0733ch),a
        ld      iy,0734bh
        ld      hl,0025dh
        ld      de,00001h
        ld      bc,l0014h
        ld      a,004h

l0c69h:
        ld      (iy+0),l
        ld      (iy+1),h
        ld      (iy+2),e
        ld      (iy+3),d
        add     iy,bc
        dec     a
        ret     z
        jr      l0c69h

l0c7bh:
        defb    083h,0c3h,0c3h,0c3h,0c3h,0c3h,0c3h,079h
        defb    000h,000h,000h,000h,054h,002h,050h,002h
        defb    080h,0adh,000h,000h,08ah,0cfh,0cfh,083h
        defb    0c3h,0c3h,0c3h,0c3h,0c3h,0c3h,079h,000h
        defb    000h,000h,000h,05ch,0ceh,050h,002h,080h
        defb    0adh,000h,000h,082h,0cfh,0b3h

l0ca9h:
        defb    07ch,000h,07dh,000h,000h,000h,000h,005h
        defb    0cfh,0adh,000h,000h,001h,0cfh

l0cb7h:
        ld      a,(de)
        cp      (hl)
        jr      nz,l0cc2h
        inc     hl
        inc     de
        dec     bc
        ld      a,b
        or      c
        jr      nz,l0cb7h

l0cc2h:
        scf
        ret

l0cc4h:
        push    de
        push    hl
        ld      bc,00008h
        add     hl,bc
        ld      bc,00200h

l0ccdh:
        ld      a,(iy+0)
        call    l0ceeh
        jr      z,l0ce5h
        ld      a,(iy+1)
        call    l0ceeh
        jr      z,l0ce5h
        ld      a,(iy+2)
        call    l0ceeh
        jr      nz,l0ccdh

l0ce5h:
        pop     iy
        pop     de
        ld      a,001h
        call    l0cf6h
        ret

l0ceeh:
        ld      (hl),a
        inc     hl
        dec     bc
        ld      e,a
        ld      a,b
        or      c
        ld      a,e
        ret

l0cf6h:
        inc     a
        push    af
        ld      a,(04204h)
        ld      (0420dh),a

l0cfeh:
        pop     af
        dec     a
        ret     z
        push    af
        ld      a,019h
        ld      (iy+0),a
        ld      a,(0420dh)
        sla     a
        sla     a
        ld      c,a
        ld      a,(04201h)
        and     007h
        or      c
        ld      (iy+1),a
        ld      hl,(04202h)
        ld      a,h
        ld      (iy+2),a
        ld      a,l
        ld      (iy+3),a
        ld      hl,(0739bh)
        ld      a,h
        ld      (iy+4),a
        ld      a,l
        ld      (iy+5),a
        xor     a
        ld      (iy+6),a
        ld      (iy+7),a
        ld      bc,00208h
        add     iy,bc
        ld      (iy+0),a
        ld      (iy+1),a
        inc     iy
        inc     iy
        ld      a,(0420dh)
        inc     a
        ld      (0420dh),a
        cp      018h
        jr      c,l0cfeh
        ld      a,000h
        ld      (0420dh),a
        jr      l0cfeh

l0d56h:
        xor     a
        or      c
        jr      z,l0d5bh
        inc     b

l0d5bh:
        ld      a,b
        sla     a
        sla     a
        add     a,b
        ld      c,a
        ret

l0d63h:
        ld      a,(ix+6)
        cp      018h
        ret     nc
        ld      a,(ix+3)
        cp      003h
        ret     nc

l0d6fh:
        ld      l,(ix+4)
        ld      h,(ix+5)
        ld      de,00258h
        scf
        ccf
        sbc     hl,de
        ret     nc
        ld      a,(ix+2)
        cp      004h
        ret

l0d83h:
        ld      b,(ix+6)
        ld      a,018h
        sub     b
        cp      018h
        jr      z,l0d91h
        jr      c,l0d91h
        ld      a,018h

l0d91h:
        ld      h,a
        ld      l,000h
        ld      d,(ix+10)
        ld      e,(ix+9)
        push    hl
        xor     a
        sbc     hl,de
        pop     hl
        jr      c,l0da2h
        ex      de,hl

l0da2h:
        ld      (ix+24),l
        ld      (ix+25),h
        ret

l0da9h:
        ld      l,(ix+9)
        ld      h,(ix+10)
        ld      e,(ix+24)
        ld      d,(ix+25)
        xor     a
        sbc     hl,de
        ld      (ix+9),l
        ld      (ix+10),h
        ret     z
        ld      a,(ix+13)
        ld      h,(ix+12)
        ld      l,(ix+11)
        add     hl,de
        jr      nc,l0dcch
        inc     a

l0dcch:
        add     hl,de
        jr      nc,l0dd0h
        inc     a

l0dd0h:
        ld      (ix+11),l
        ld      (ix+12),h
        ld      (ix+13),a
        ld      a,(ix+6)
        add     a,018h
        ld      (ix+6),a
        cp      018h
        jr      c,l0e07h
        ld      a,000h
        ld      (ix+6),a
        ld      a,(ix+3)
        inc     a
        ld      (ix+3),a
        cp      003h
        jr      c,l0e07h
        ld      a,000h
        ld      (ix+3),a
        ld      l,(ix+4)
        ld      h,(ix+5)
        inc     hl
        ld      (ix+4),l
        ld      (ix+5),h

l0e07h:
        or      001h
        ret

l0e0ah:
        ld      a,(073a3h)
        or      a
        ret     z
        push    hl
        ld      a,(ix+2)
        ld      hl,07349h
        ld      bc,l0014h
        inc     a

l0e1ah:
        dec     a
        jr      z,l0e20h
        add     hl,bc
        jr      l0e1ah

l0e20h:
        pop     bc
        push    bc
        inc     hl
        inc     hl
        ld      d,(hl)
        inc     hl
        ld      e,(hl)
        inc     hl
        xor     a
        ex      de,hl
        sbc     hl,bc
        ex      de,hl
        jr      z,l0e20h
        jr      c,l0e20h
        ld      b,(hl)
        inc     hl
        ld      c,(hl)
        pop     hl
        add     hl,bc
        ld      (04202h),hl
        ret

l0e3ah:
        ld      h,(ix+5)
        ld      l,(ix+4)
        inc     hl
        ld      (ix+5),h
        ld      (ix+4),l
        call    l0d6fh
        ret     c
        ld      hl,00256h
        ld      (ix+5),h
        ld      (ix+4),l
        ret

l0e55h:
        ld      (04200h),a
        out     (090h),a
        call    l0e5eh
        ret

l0e5eh:
        push    bc
        ld      b,004h

l0e61h:
        call    l125ch

l0e64h:
        in      a,(080h)
        and     001h
        jr      z,l0e7ah
        ld      a,(0420ah)
        or      a
        jr      z,l0e64h
        dec     b
        jr      nz,l0e61h
        call    l126dh
        scf
        ccf
        pop     bc
        ret

l0e7ah:
        call    l126dh
        scf
        pop     bc
        ret

l0e80h:
        ld      a,001h
        out     (021h),a
        xor     a
        out     (021h),a
        ld      a,00ch
        out     (020h),a
        and     004h
        out     (020h),a
        ret

l0e90h:
        ld      b,004h

l0e92h:
        call    l125ch

l0e95h:
        ld      a,(0420ah)
        or      a
        jr      z,l0e95h
        dec     b
        jr      nz,l0e92h
        ret

l0e9fh:
        in      a,(080h)
        and     002h
        xor     002h
        scf
        ret     z
        call    l126dh
        ret

l0eabh:
        or      004h
        push    af
        call    l0e5eh
        pop     bc
        ret     nc
        ld      a,006h
        or      b
        ld      c,a
        ld      a,b
        out     (020h),a

l0ebah:
        ld      d,001h

l0ebch:
        dec     d
        jr      nz,l0ebch
        ld      a,c
        out     (020h),a
        ld      a,b
        out     (020h),a
        dec     hl
        ld      a,h
        ld      a,h
        or      l
        jr      nz,l0ebah
        ld      a,004h
        out     (020h),a
        scf
        ret

        ld      hl,0ffffh

l0ed4h:
        scf
        ret     z
        dec     hl
        ld      a,h
        or      l
        ret     z
        jr      l0ed4h

l0edch:
        dec     a
        cp      0ffh
        jr      nz,l0ee3h
        ld      a,017h

l0ee3h:
        push    af
        ld      a,000h
        ld      (04207h),a

l0ee9h:
        ld      hl,03997h
        ld      bc,00004h
        ld      a,000h
        ld      (0420ch),a
        call    l0f96h
        pop     bc
        ret     nc
        ld      a,000h
        ret     nz
        push    bc
        ld      a,(04207h)
        inc     a
        ld      (04207h),a
        cp      060h
        scf
        jr      z,l0f55h
        ld      a,(0420ch)
        or      a
        jr      nz,l0ee9h
        ld      a,(0732fh)
        and     003h
        ld      b,a
        ld      a,(04201h)
        and     007h
        cp      b
        scf
        jr      nz,l0f55h
        ld      a,(07330h)
        ld      d,a
        ld      a,(07331h)
        ld      e,a
        ld      hl,(04202h)
        xor     a
        sbc     hl,de
        scf
        jr      nz,l0f55h
        ld      a,(073a3h)
        or      a
        jr      z,l0f47h
        ld      a,(07332h)
        ld      d,a
        ld      a,(07333h)
        ld      e,a
        ld      hl,(0739bh)
        xor     a
        sbc     hl,de
        scf
        ccf
        jr      nz,l0f55h

l0f47h:
        ld      a,(0732fh)
        srl     a
        srl     a
        pop     bc
        cp      b
        scf
        ret     z
        push    bc
        jr      l0ee9h

l0f55h:
        pop     bc
        jr      nc,l0f5ch
        xor     a
        dec     a
        scf
        ret

l0f5ch:
        xor     a
        inc     a
        scf
        ret

l0f60h:
        ld      a,(ix+19)
        and     060h
        sra     a
        sra     a
        or      (ix+3)

l0f6ch:
        push    bc
        ld      (04201h),a
        sla     a
        sla     a
        ld      b,a
        ld      a,(04200h)
        or      b
        out     (090h),a
        pop     bc
        ret

l0f7dh:
        call    l0e5eh
        ret     nc
        call    l0e9fh
        ret     nz
        di
        call    l0fddh
        ld      a,024h
        out     (020h),a
        ld      a,004h
        out     (020h),a
        ei
        call    l0e9fh
        ret

l0f96h:
        call    l0e5eh
        ret     nc
        call    l0fedh
        ld      a,014h
        out     (020h),a
        ld      a,004h
        out     (020h),a
        xor     a
        scf
        ret

l0fa8h:
        ld      a,(ix+21)
        ld      (ix+30),a
        ld      a,(ix+22)
        ld      (ix+31),a
        xor     a
        ld      (ix+29),a
        ld      (ix+28),a
        scf
        ret

l0fbdh:
        ld      hl,l0fc7h
        ld      b,016h
        ld      c,000h
        otir
        ret

l0fc7h:
        defb    083h,0c3h,0c3h,0c3h,0c3h,0c3h,0c3h,079h
        defb    000h,000h,000h,000h,054h,0ceh,050h,0ceh
        defb    080h,0adh,000h,000h,08ah,0cfh

l0fddh:
        ld      a,000h
        out     (050h),a
        ld      (04221h),hl
        ld      hl,06000h
        ld      (04217h),hl
        jp      l0ffah

l0fedh:
        ld      a,000h
        out     (050h),a
        ld      (04217h),hl
        ld      hl,06000h
        ld      (04221h),hl

l0ffah:
        dec     bc
        ld      (04219h),bc
        ld      hl,0420fh
        ld      b,017h
        ld      c,000h
        otir
        ld      a,087h
        out     (000h),a
        ret

l100dh:
        xor     a
        cp      c
        jr      nz,l105ch
        inc     a
        cp      b
        jr      nz,l105ch
        ld      a,088h
        out     (050h),a
        ld      a,079h
        ld      (07338h),a
        ld      (0422dh),a
        ld      (04238h),hl
        ld      (0422eh),de
        xor     a
        ex      de,hl
        dec     bc
        adc     hl,bc
        jp      m,l1055h
        ld      hl,0003fh
        ld      (04230h),hl
        ld      hl,04226h
        ld      b,017h
        ld      c,000h
        otir
        ld      b,004h
        ld      c,000h
        ld      a,087h
        ld      d,0b3h
        ld      e,0d3h
        jr      l104fh

l104bh:
        out     (c),d
        out     (c),e

l104fh:
        out     (c),a
        djnz    l104bh
        scf
        ret

l1055h:
        sbc     hl,bc
        inc     bc
        ex      de,hl
        jp      l10a9h

l105ch:
        ld      a,088h
        out     (050h),a
        ld      a,079h
        ld      (07338h),a
        jr      l1070h

l1067h:
        ld      a,088h
        out     (050h),a
        ld      a,07dh
        ld      (07338h),a

l1070h:
        inc     b

l1071h:
        dec     b
        jr      z,l1098h
        push    bc
        ld      bc,00100h
        push    de
        push    hl
        call    l109ch
        pop     hl
        ld      de,00105h
        add     hl,de
        ex      (sp),hl
        ld      de,00100h
        add     hl,de
        bit     7,h
        jr      z,l1093h
        res     7,h
        ld      a,(ix+13)
        inc     a
        out     (030h),a

l1093h:
        ex      de,hl
        pop     hl
        pop     bc
        jr      l1071h

l1098h:
        xor     a
        or      c
        scf
        ret     z

l109ch:
        ld      a,(07338h)
        ld      (0422dh),a
        ld      (0422eh),de
        ld      (04238h),hl

l10a9h:
        ld      hl,08000h
        xor     a
        sbc     hl,de
        ex      de,hl
        ld      h,b
        ld      l,c
        xor     a
        sbc     hl,de
        jr      c,l10d5h
        jr      z,l10d5h
        push    hl
        push    de
        ld      b,d
        ld      c,e
        call    l10d5h
        ld      a,(ix+13)
        inc     a
        out     (030h),a
        ld      hl,00000h
        ld      (0422eh),hl
        ld      hl,(04238h)
        pop     bc
        add     hl,bc
        ld      (04238h),hl
        pop     bc

l10d5h:
        xor     a
        ld      d,a
        ld      e,a
        or      c
        jr      nz,l10e6h
        ld      a,b
        ld      b,c
        add     a,a
        rl      b
        add     a,a
        rl      b
        ld      c,a
        jr      l1109h

l10e6h:
        ld      a,c
        dec     a
        or      b
        jr      z,l1158h
        ld      d,006h
        ld      e,000h
        xor     a

l10f0h:
        rr      b
        rr      c
        rr      e
        dec     d
        jp      nz,l10f0h
        srl     e
        srl     e
        ld      a,e
        or      a
        jr      z,l1109h
        dec     a
        jr      nz,l1108h
        ld      e,041h
        dec     bc

l1108h:
        dec     e

l1109h:
        push    de
        push    bc
        ld      hl,0003fh
        ld      (04230h),hl
        ld      hl,04226h
        ld      b,017h
        ld      c,000h
        otir
        pop     bc
        ld      a,c
        or      b
        jp      z,l1133h
        ld      b,c
        ld      c,000h
        ld      a,087h
        ld      d,0b3h
        ld      e,0d3h
        jr      l112fh

l112bh:
        out     (c),d
        out     (c),e

l112fh:
        out     (c),a
        djnz    l112bh

l1133h:
        pop     bc
        ld      a,b
        or      c
        scf
        ret     z
        ld      a,(07338h)
        and     0e7h
        out     (000h),a
        ld      a,c
        out     (000h),a
        ld      a,b
        out     (000h),a
        ld      a,0b3h
        out     (000h),a
        ld      a,0d3h
        out     (000h),a
        ld      a,087h
        out     (000h),a
        scf
        ret

l1153h:
        ld      a,087h
        out     (000h),a
        ret

l1158h:
        ld      iy,04226h
        ld      (iy+10),c
        ld      (iy+11),b
        ld      hl,04226h
        ld      b,017h
        ld      c,000h
        otir
        ld      a,(07338h)
        cp      079h
        jr      nz,l11a3h
        push    ix
        ld      ix,0733dh
        ld      a,(iy+8)
        ld      (ix+3),a
        ld      a,(iy+9)
        ld      (ix+4),a
        ld      e,(iy+18)
        ld      d,(iy+19)
        dec     de
        ld      (ix+10),e
        ld      (ix+11),d
        ld      de,00001h
        ld      (ix+5),e
        ld      (ix+6),d
        ld      hl,0733dh
        ld      b,00eh
        otir
        pop     ix

l11a3h:
        call    l1153h
        ret

l11a7h:
        ld      a,0ffh
        ld      (04205h),a
        ld      (04208h),a
        ld      a,l
        out     (010h),a
        ld      a,003h
        out     (010h),a
        out     (011h),a
        out     (012h),a
        out     (013h),a
        ret

l11bdh:
        push    af
        ld      a,(04208h)
        inc     a
        jr      z,l11d4h
        cp      018h
        jr      c,l11d1h
        ld      a,(04206h)
        inc     a
        ld      (04206h),a
        ld      a,000h

l11d1h:
        ld      (04208h),a

l11d4h:
        ld      a,003h
        out     (011h),a
        pop     af
        ei
        reti

l11dch:
        push    af
        ld      a,(04205h)
        inc     a
        jr      z,l11f7h
        ld      a,000h
        ld      (04208h),a
        ld      a,(04206h)
        inc     a
        ld      (04206h),a
        ld      a,0c7h
        out     (010h),a
        ld      a,001h
        out     (010h),a

l11f7h:
        pop     af
        ei
        reti

l11fbh:
        push    af
        ld      a,003h
        out     (012h),a
        pop     af
        ei
        reti

l1204h:
        push    af
        ld      a,(0420bh)
        inc     a
        ld      (0420bh),a
        cp      02eh
        jr      c,l1219h
        ld      a,003h
        out     (013h),a
        ld      a,001h
        ld      (0420ah),a

l1219h:
        pop     af
        ei
        reti

l121dh:
        ld      b,a
        ld      a,0c7h
        out     (011h),a
        ld      a,001h
        out     (011h),a
        xor     a
        ld      (04205h),a
        ld      (04206h),a
        call    l125ch

l1230h:
        ld      a,(04208h)
        cp      b
        jr      z,l124ch
        ld      a,(0420ah)
        or      a
        jr      z,l1230h
        call    l126dh
        ld      a,0ffh
        ld      (04205h),a
        ld      (04208h),a
        ld      a,003h
        out     (010h),a
        ret

l124ch:
        call    l126dh
        ld      a,0ffh
        ld      (04205h),a
        ld      (04208h),a
        ld      a,003h
        out     (010h),a
        ret

l125ch:
        ld      a,000h
        ld      (0420ah),a
        ld      (0420bh),a
        ld      a,0a7h
        out     (013h),a
        ld      a,0ffh
        out     (013h),a
        ret

l126dh:
        di
        ld      a,003h
        out     (013h),a
        ei
        ret

l1274h:
        ld      a,0ffh
        out     (022h),a
        ld      a,0c0h
        out     (022h),a
        ld      a,l
        out     (022h),a
        ld      a,0b7h
        out     (022h),a
        ld      a,07fh
        out     (022h),a
        xor     a
        out     (020h),a
        ld      a,0ffh
        out     (023h),a
        ld      a,0feh
        out     (023h),a
        ret

l1293h:
        push    af
        ld      a,001h
        ld      (0420ch),a
        pop     af
        ei
        reti

        defs    02000h-$,0ffh
