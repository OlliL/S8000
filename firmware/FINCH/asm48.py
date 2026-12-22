#!/usr/bin/env python3
"""Small assembler for the Intel MCS-48 family (8048, 8049, 8748, 8749).

Usage: asm48.py source.asm output.bin

Syntax: Intel mnemonics, "label:", "name: equ expr", "org", "db", "ds", "end",
";" starts a comment. Numbers: 12, 0ch, 00001100b, 'c'. Expressions use the
Python operators + - * / % & | ^ ~ << >> and parentheses; "$" is the address of
the statement. Unused bytes are 0. Jumps and "movp" stay inside their 256-byte
page where the processor requires it; the assembler checks this for jumps.
"""
import re
import sys


def build_table():
    """Return {pattern: (opcode, kind)}, kind: 0, 'imm', 'page' or 'long'."""
    t = {}

    def add(text, opcode, kind=0):
        t[text] = (opcode, kind)

    for i in range(8):
        r = 'r%d' % i
        for name, base in (('add a,%s', 0x68), ('addc a,%s', 0x78), ('anl a,%s', 0x58),
                           ('orl a,%s', 0x48), ('xrl a,%s', 0xd8), ('inc %s', 0x18),
                           ('dec %s', 0xc8), ('mov a,%s', 0xf8), ('mov %s,a', 0xa8),
                           ('xch a,%s', 0x28)):
            add(name % r, base + i)
        add('mov %s,#' % r, 0xb8 + i, 'imm')
        add('djnz %s,' % r, 0xe8 + i, 'page')
        add('jb%d ' % i, 0x12 + 0x20 * i, 'page')
        add('jmp %d' % i, 0x04 + 0x20 * i, 'long')
        add('call %d' % i, 0x14 + 0x20 * i, 'long')
    for i in range(2):
        r = '@r%d' % i
        for name, base in (('add a,%s', 0x60), ('addc a,%s', 0x70), ('anl a,%s', 0x50),
                           ('orl a,%s', 0x40), ('xrl a,%s', 0xd0), ('inc %s', 0x10),
                           ('mov a,%s', 0xf0), ('mov %s,a', 0xa0), ('xch a,%s', 0x20),
                           ('xchd a,%s', 0x30), ('movx a,%s', 0x80), ('movx %s,a', 0x90)):
            add(name % r, base + i)
        add('mov %s,#' % r, 0xb0 + i, 'imm')
        add('sel rb%d' % i, 0xc5 + 0x10 * i)
        add('sel mb%d' % i, 0xe5 + 0x10 * i)
    for i in range(4):
        p = 'p%d' % (i + 4)
        for name, base in (('movd a,%s', 0x0c), ('movd %s,a', 0x3c), ('orld %s,a', 0x8c),
                           ('anld %s,a', 0x9c)):
            add(name % p, base + i)
    for i, p in enumerate(('bus', 'p1', 'p2')):
        add('orl %s,#' % p, 0x88 + i, 'imm')
        add('anl %s,#' % p, 0x98 + i, 'imm')
    for text, op in (('add a,#', 0x03), ('addc a,#', 0x13), ('mov a,#', 0x23), ('orl a,#', 0x43),
                     ('anl a,#', 0x53), ('xrl a,#', 0xd3)):
        add(text, op, 'imm')
    for text, op in (('jtf ', 0x16), ('jnt0 ', 0x26), ('jt0 ', 0x36), ('jnt1 ', 0x46),
                     ('jt1 ', 0x56), ('jf1 ', 0x76), ('jni ', 0x86), ('jnz ', 0x96),
                     ('jf0 ', 0xb6), ('jz ', 0xc6), ('jnc ', 0xe6), ('jc ', 0xf6)):
        add(text, op, 'page')
    for text, op in (('nop', 0x00), ('en i', 0x05), ('dec a', 0x07), ('ins a,bus', 0x08),
                     ('in a,p1', 0x09), ('in a,p2', 0x0a), ('dis i', 0x15), ('inc a', 0x17),
                     ('en tcnti', 0x25), ('clr a', 0x27), ('dis tcnti', 0x35), ('cpl a', 0x37),
                     ('outl p1,a', 0x39), ('outl p2,a', 0x3a), ('mov a,t', 0x42),
                     ('strt cnt', 0x45), ('swap a', 0x47), ('strt t', 0x55), ('da a', 0x57),
                     ('mov t,a', 0x62), ('stop tcnt', 0x65), ('rrc a', 0x67), ('ent0 clk', 0x75),
                     ('rr a', 0x77), ('ret', 0x83), ('clr f0', 0x85), ('retr', 0x93),
                     ('cpl f0', 0x95), ('clr c', 0x97), ('movp a,@a', 0xa3), ('clr f1', 0xa5),
                     ('cpl c', 0xa7), ('jmpp @a', 0xb3), ('cpl f1', 0xb5), ('mov a,psw', 0xc7),
                     ('mov psw,a', 0xd7), ('movp3 a,@a', 0xe3), ('rl a', 0xe7), ('rlc a', 0xf7),
                     ('outl bus,a', 0x02)):
        add(text, op)
    return t


TABLE = build_table()
SIZE = {0: 1, 'imm': 2, 'page': 2, 'long': 2}


def strip_comment(line):
    quote = False
    for i, c in enumerate(line):
        if c == "'":
            quote = not quote
        elif c == ';' and not quote:
            return line[:i]
    return line


def evaluate(expr, symbols, pc):
    def token(m):
        s = m.group(0)
        if s == '$':
            return str(pc)
        if s[0] == "'":
            return str(ord(s[1]))
        if s[0].isdigit():
            low = s.lower()
            if low.endswith('h'):
                return str(int(low[:-1], 16))
            if low.endswith('b'):
                return str(int(low[:-1], 2))
            return str(int(low))
        return str(symbols[s])
    text = re.sub(r"'.'|\$|\w+", token, expr).replace('/', '//')
    if not re.fullmatch(r'[\d\s+\-*/%&|^~<>()]+', text):
        raise ValueError('bad expression: ' + expr)
    return eval(text, {'__builtins__': {}})


def match(statement):
    """Return (opcode, kind, operand expression) of an instruction."""
    words = statement.split(None, 1)
    mnemonic = words[0].lower()
    operands = [x.strip() for x in words[1].split(',')] if len(words) > 1 else []
    plain = (mnemonic + ' ' + ','.join(x.lower() for x in operands)).strip()
    if plain in TABLE and TABLE[plain][1] == 0:
        return TABLE[plain][0], 0, None
    if mnemonic in ('jmp', 'call'):
        return (0x04 if mnemonic == 'jmp' else 0x14), 'long', operands[0]
    if len(operands) == 2 and operands[1].startswith('#'):
        key = '%s %s,#' % (mnemonic, operands[0].lower())
        return TABLE[key] + (operands[1][1:],)
    if len(operands) == 2:
        return TABLE['%s %s,' % (mnemonic, operands[0].lower())] + (operands[1],)
    return TABLE[mnemonic + ' '] + (operands[0],)


def assemble(lines):
    symbols, items, pc = {}, [], 0
    for number, line in enumerate(lines, 1):
        try:
            text = strip_comment(line).strip()
            m = re.match(r'(\w+):\s*(.*)', text)
            if m:
                name, text = m.groups()
                if name in symbols:
                    raise ValueError('duplicate label ' + name)
                e = re.match(r'equ\s+(.*)', text, re.I)
                symbols[name] = evaluate(e.group(1), symbols, pc) if e else pc
                if e:
                    continue
            if not text:
                continue
            word, _, rest = text.partition(' ')
            word, rest = word.lower(), rest.strip()
            if word == 'end':
                break
            if word == 'org':
                pc = evaluate(rest, symbols, pc)
            elif word == 'ds':
                pc += evaluate(rest, symbols, pc)
            elif word == 'db':
                values = rest.split(',')
                items.append((number, pc, 'db', values))
                pc += len(values)
            else:
                op = match(text)
                items.append((number, pc, 'op', op))
                pc += SIZE[op[1]]
        except (KeyError, ValueError, IndexError, SyntaxError) as e:
            sys.exit('line %d: %s: %s' % (number, e, line.rstrip()))
    image, used = bytearray(), set()
    for number, pc, what, data in items:
        try:
            if what == 'db':
                code = [evaluate(v, symbols, pc) & 0xff for v in data]
            else:
                opcode, kind, expr = data
                code = [opcode]
                if kind:
                    value = evaluate(expr, symbols, pc)
                    if kind == 'long':
                        if not 0 <= value < 0x800:
                            raise ValueError('target outside the 2 KB bank')
                        code[0] |= value >> 8 << 5
                    elif kind == 'page' and value >> 8 != (pc + 1) >> 8:
                        raise ValueError('target in another page')
                    elif kind == 'imm' and not -256 <= value <= 255:
                        raise ValueError('value too large')
                    code.append(value & 0xff)
        except (KeyError, ValueError, SyntaxError) as e:
            sys.exit('line %d: %s' % (number, e))
        for i, byte in enumerate(code, pc):
            if i in used:
                sys.exit('line %d: address %03xh used twice' % (number, i))
            used.add(i)
            if i >= len(image):
                image.extend(bytes(i + 1 - len(image)))
            image[i] = byte
    return bytes(image)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding='ascii') as source:
        result = assemble(source.readlines())
    with open(sys.argv[2], 'wb') as output:
        output.write(result)
