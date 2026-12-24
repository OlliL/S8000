// Register file layout for the Z8000 core, as in MAME
#pragma once
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
#define BYTE_XOR_BE(a)  ((a) ^ 1)
#define BYTE4_XOR_BE(a) ((a) ^ 3)
#define BYTE8_XOR_BE(a) ((a) ^ 7)
#else
#define BYTE_XOR_BE(a)  (a)
#define BYTE4_XOR_BE(a) (a)
#define BYTE8_XOR_BE(a) (a)
#endif
