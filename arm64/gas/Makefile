# Compila el módulo evaluar_gas en la Raspberry Pi (ARM64)
# Uso: make        -> compila
#      make test   -> corre las pruebas
#      make clean  -> borra los archivos generados

AS = as
LD = ld

all: evaluar_gas

utils.o: utils.s
	$(AS) -g -o utils.o utils.s

evaluar_gas.o: evaluar_gas.s
	$(AS) -g -o evaluar_gas.o evaluar_gas.s

evaluar_gas: evaluar_gas.o utils.o
	$(LD) -o evaluar_gas evaluar_gas.o utils.o

test: evaluar_gas
	./test_gas.sh

clean:
	rm -f *.o evaluar_gas
