#!/bin/bash
# 사용: bash ~/trial.sh 이름 [최대초]
source ~/env17.sh; date +%T; python3 ~/dockstat.py 1.5 | tee /tmp/ds | grep -v "^\[\|^x\|^y"
ok=$(awk '/^d\[m\]/{d=$3}/^alpha/{a=$2; a=$3}END{if(d>0.25&&d<1.3&&a<50&&a>-50)print 1}' /tmp/ds); tail -1 ~/contact.log
if [ "$ok" = 1 ] || [ "$3" = search ]; then python3 ~/dockrun.py $1 ${2:-45} $3; else echo "자리가 이상해서 출발 안 함"; fi
tail -3 ~/contact.log; vcgencmd pmic_read_adc EXT5V_V; grep "모드\|WARN\|못 찾음" ~/fuzzy.log | tail -5 | cut -c1-230; cp ~/fuzzy.log ~/runs/$1.log
