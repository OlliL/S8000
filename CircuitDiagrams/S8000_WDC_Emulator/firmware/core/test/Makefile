# Runs on the PC: the core must not depend on the processor
test: test_controller.c ../controller.c ../address.c ../*.h
	gcc -std=gnu11 -O2 -g -Wall -Wextra -fsanitize=address,undefined -o test_controller test_controller.c ../controller.c ../address.c
	./test_controller
clean:
	rm -f test_controller
.PHONY: test clean
