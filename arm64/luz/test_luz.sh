#!/bin/bash
runner=()
if [[ -n ${RUN:-} ]]; then runner=("$RUN"); fi
ok=0; fail=0
check() {
  local expected=$1; shift
  "${runner[@]}" ./control_luz "$@"
  local actual=$?
  if [[ $actual == "$expected" ]]; then
    printf 'OK %q -> %s\n' "$*" "$actual"; ((ok+=1))
  else
    printf 'FALLO %q -> %s (esperado %s)\n' "$*" "$actual" "$expected"; ((fail+=1))
  fi
}
for n in 0 150 399 400; do check 1 "$n"; done
for n in 401 700 1023; do check 2 "$n"; done
for n in abc '' -10 1024 2000 18446744073709551616; do check 0 "$n"; done
check 0
check 0 150 200
echo "Exitosas: $ok; fallidas: $fail"
[[ $fail == 0 ]]
