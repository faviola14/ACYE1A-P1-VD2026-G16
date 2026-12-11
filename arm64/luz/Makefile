ifeq ($(shell uname -m),aarch64)
AS = as
LD = ld
RUN =
else
AS = aarch64-linux-gnu-as
LD = aarch64-linux-gnu-ld
RUN = qemu-aarch64
endif
.PHONY: all test clean
all: control_luz
%.o: %.s
	$(AS) -g -o $@ $<
control_luz: control_luz.o utils.o
	$(LD) -o $@ $^
test: control_luz
	RUN="$(RUN)" bash test_luz.sh
clean:
	rm -f *.o control_luz
