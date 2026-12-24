; The boot file system in flash
	.section .progmem.data,"a",@progbits
	.global image_start
	.global image_end
image_start:
	.incbin "boot.img"
image_end:
	.balign 2
