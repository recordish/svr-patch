#!/usr/bin/env python3
"""svr - 스스로 코딩하고 시험에 통과한 것만 남기는 오프라인 AI.
갤럭시(Termux)·윈도우·맥 공용. 파이썬 기본 기능만 쓴다.
AI는 svr 폴더에 넣어 둔 내장 엔진(llama.cpp)이나 Ollama 같은 로컬 서버를 쓴다(SVR_URL, SVR_MODEL로 바꿀 수 있음)."""
import webbrowser, select, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ast, atexit, base64, codecs, datetime, functools, hashlib, hmac, json, math, operator, os, random, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path

HOME = Path(os.environ.get("SVR_HOME", Path.home() / "svr"))
URL = URL0 = os.environ.get("SVR_URL", "http://127.0.0.1:11434/v1").rstrip("/")
TASKS, SKILLS, LOG, LOCK = HOME / "tasks.json", HOME / "skills", HOME / "log.jsonl", HOME / "tasks.lock"
LESSONS, PRACTICE, MISSES, SCORES, CONF, PACKS = (HOME / x for x in ("lessons.json", "practice.json", "misses.json", "scores.json", "settings.json", "packs"))
VERSION = 46  # 패치를 낼 때마다 1씩 올린다
PATCH_URL = os.environ.get("SVR_PATCH_URL", "https://raw.githubusercontent.com/recordish/svr-patch/main/patch-svr.json")  # 새 판을 올려 두는 인터넷 주소. 비어 있으면 공유 폴더에서만 받는다
PUB = int("cf7160b5ac6191223839ee9a64743aa327aaa82c46d851279b6d949e54f526b6aaddf3e089629a435ab02ac30ea49880c03346131feae50504156e4f971f9820987bd7d6be085dfead6d7d985fde79ce5b26613a400fd1107fd7d150faf774761fc84bff9008413aac0bf24e189025a5c622e23695e858f882a03927b12cc4a1e735996c2a50482e4c925b4d979e3aa82de070c4a8c128c3d2a806bce708c4a33295b68c07e1a0ac559fc30d9248300a696e97786e7c785aef582d35c6f0376a894a629e9cd1b0818fd2036b4dfa229bbf199fb186d4c305edd78b3f775f1f6733ff9f00f73e99bb8fb68846b641489342f4f410e929843348ce6240a8768b61d5e9b7150bf64227d01e30566e2045d94a6057b90b338e78e3691f0e997ccc50cacb71c9e73fa4e97f958e872b3ed246200593c0d1885fa7c3b777bd9098e4393274f5fe7130e5fbfc572d1ef09f207a3060205b7f60cd442b0438ae5c7bd5b30489bcdfad64aaf2520149674042fc5c7e5db0ed4f7adf11c468cfc9cf73a6b9", 16)  # 패치 서명을 확인하는 공개 열쇠
TRIES, LIMIT = 4, 8  # 한 문제를 고쳐 보는 횟수, 코드 실행 제한(초)

# ---------- 처음 들어 있는 할 일: [설명, 보기(AI에게 보여 줌), 숨긴 시험(보여 주지 않음)] ----------
SEED = {
 "battery_hours": ["배터리 용량(mAh), 전압(V), 기기 소비전력(W)을 받아 쓸 수 있는 시간을 소수 첫째 자리로 반올림해 돌려준다. 시간 = mAh/1000*V/W. W가 0 이하이면 0.0",
  [[[10000,3.7,5],7.4],[[4000,3.85,2],7.7]], [[[20000,3.7,10],7.4],[[5000,3.7,0],0.0],[[1000,3.7,3],1.2]]],
 "water_need": ["사람 수와 날 수를 받아 필요한 물(리터)을 돌려준다. 한 사람이 하루 3리터. 음수가 하나라도 있으면 0",
  [[[4,3],36],[[1,1],3]], [[[2,14],84],[[-1,3],0],[[0,5],0]]],
 "to_morse": ["영어와 숫자 문장을 모스 부호로 바꾼다. 글자 사이는 빈칸 하나, 낱말 사이는 ' / '. 모르는 글자는 버린다",
  [[["SOS"],"... --- ..."],[["hi 5"],".... .. / ....."]],
  [[["Help me"],".... . .-.. .--. / -- ."],[["A1!"],".- .----"],[["QZ 90"],"--.- --.. / ----. -----"]]],
 "distance_km": ["위도1, 경도1, 위도2, 경도2(도)를 받아 두 곳의 거리(km)를 하버사인 공식으로 구해 소수 첫째 자리로 반올림한다. 지구 반지름은 6371",
  [[[37.5665,126.978,35.1796,129.0756],325.1],[[0,0,0,1],111.2]], [[[10,20,10,20],0.0],[[0,0,0,180],20015.1]]],
 "food_days": ["식량 목록(각각 {'name','kcal','count'})과 사람 수, 한 사람 하루 kcal을 받아 버틸 수 있는 날 수를 내림한 정수로 돌려준다. 사람 수나 하루 kcal이 0 이하이면 0",
  [[[[{"name":"쌀","kcal":3500,"count":4}],2,2000],3],[[[],2,2000],0]],
  [[[[{"name":"라면","kcal":500,"count":10},{"name":"캔","kcal":200,"count":5}],1,2000],3],[[[{"name":"a","kcal":100,"count":1}],0,2000],0]]],
 "add_times": ["'시:분' 글자 목록을 모두 더해 '시:분' 글자로 돌려준다. 분은 두 자리, 시는 24를 넘을 수 있다. 빈 목록이면 '0:00'",
  [[[["1:30","2:45"]],"4:15"],[[[]],"0:00"]], [[[["23:59","0:01"]],"24:00"],[[["10:05","20:10"]],"30:15"]]],
 "days_between": ["'YYYY-MM-DD' 날짜 두 개를 받아 사이의 날 수를 0 이상의 정수로 돌려준다",
  [[["2026-01-01","2026-01-31"],30],[["2026-03-01","2026-02-28"],1]], [[["2024-02-28","2024-03-01"],2],[["2026-12-31","2026-12-31"],0]]],
 "find_phones": ["글에서 한국 휴대폰 번호(010으로 시작하는 11자리, 중간에 '-'나 빈칸이 있을 수 있음)를 찾아 '010-1234-5678' 꼴의 목록으로 나온 순서대로 돌려준다. 같은 번호는 한 번만",
  [[["집 010-1234-5678"],["010-1234-5678"]],[["01011112222 또는 010 3333 4444"],["010-1111-2222","010-3333-4444"]]],
  [[["없음 02-123-4567"],[]],[["010-1111-2222, 01011112222"],["010-1111-2222"]]]],
 "split_bill": ["{이름: 낸 돈}을 받아 똑같이 나눌 때 각자 더 내야 할 돈(양수) 또는 돌려받을 돈(음수)을 {이름: 정수}로 돌려준다. 한 사람 몫은 전체를 사람 수로 나눠 반올림한다. 비어 있으면 {}",
  [[[{"가":30000,"나":0,"다":0}],{"가":-20000,"나":10000,"다":10000}],[[{}],{}]], [[[{"a":100,"b":300}],{"a":100,"b":-100}],[[{"a":5000}],{"a":0}]]],
 "pack_bag": ["물건 목록(각각 {'name','weight','value'})과 최대 무게(정수)를 받아, 무게 합이 최대 무게를 넘지 않으면서 얻을 수 있는 value 합의 최댓값을 돌려준다. 물건은 한 번씩만 쓴다",
  [[[[{"name":"물","weight":3,"value":10},{"name":"책","weight":2,"value":1}],3],10],[[[],5],0]],
  [[[[{"name":"a","weight":3,"value":4},{"name":"b","weight":4,"value":5},{"name":"c","weight":5,"value":7}],7],9],[[[{"name":"a","weight":5,"value":10},{"name":"b","weight":3,"value":7},{"name":"c","weight":3,"value":7}],6],14]]],
 "pill_days": ["약 개수와 하루에 먹는 개수를 받아 온전히 먹을 수 있는 날 수(내림한 정수)를 돌려준다. 하루 개수가 0 이하이면 0",
  [[[30,3],10],[[10,4],2]], [[[5,0],0],[[0,2],0],[[7,7],1]]],
 "fuel_hours": ["연료(리터)와 한 시간에 쓰는 연료(리터)를 받아 쓸 수 있는 시간을 소수 첫째 자리로 반올림해 돌려준다. 한 시간 연료가 0 이하이면 0.0",
  [[[10,1.5],6.7],[[4,0.5],8.0]], [[[20,0],0.0],[[3,0.7],4.3]]],
 "convert_unit": ["값, 원래 단위, 바꿀 단위를 받아 바꾼 값을 소수 둘째 자리로 반올림한다. 단위는 'km'와 'mile'(1mile=1.609344km), 'kg'과 'lb'(1lb=0.45359237kg), 'C'와 'F'(F=C*9/5+32). 두 단위가 같으면 값 그대로",
  [[[10,"km","mile"],6.21],[[100,"C","F"],212.0]], [[[32,"F","C"],0.0],[[5,"lb","kg"],2.27],[[1,"mile","km"],1.61],[[7,"kg","kg"],7]]],
 "sort_schedule": ["'시:분 할 일' 글자 목록을 시각이 이른 순서로 늘어놓아 돌려준다. 시는 한 자리일 수도 있으니 숫자로 견준다",
  [[[["14:00 물 받기","09:30 점검"]],["09:30 점검","14:00 물 받기"]],[[[]],[]]], [[[["10:00 나","9:05 가"]],["9:05 가","10:00 나"]],[[["8:30 b","8:05 a"]],["8:05 a","8:30 b"]]]],
 "from_morse": ["모스 부호를 영어 대문자와 숫자로 바꾼다. 글자 사이는 빈칸 하나, 낱말 사이는 ' / '",
  [[["... --- ..."],"SOS"],[[".... .. / ....."],"HI 5"]], [[[".... . .-.. .--. / -- ."],"HELP ME"],[["--.- --.. / ----. -----"],"QZ 90"]]],
 "nearest_place": ["내 위도, 내 경도, 장소 목록(각각 {'name','lat','lon'})을 받아 하버사인 거리로 가장 가까운 장소의 name을 돌려준다. 목록이 비면 빈 글자",
  [[[37.5,127.0,[{"name":"가","lat":37.6,"lon":127.0},{"name":"나","lat":37.51,"lon":127.0}]],"나"],[[37.5,127.0,[]],""]],
  [[[60,0,[{"name":"동","lat":60,"lon":1.5},{"name":"북","lat":61,"lon":0}]],"동"],[[0,0,[{"name":"a","lat":-1,"lon":0},{"name":"b","lat":0,"lon":3}]],"a"]]],
 "split_ration": ["물건 개수와 날 수를 받아 날마다 쓸 개수 목록을 돌려준다. 되도록 똑같이 나누고 남는 것은 앞날부터 하나씩 더한다. 날 수가 0 이하이면 []",
  [[[10,3],[4,3,3]],[[2,4],[1,1,0,0]]], [[[6,2],[3,3]],[[5,0],[]],[[0,2],[0,0]]]],
 "walk_time": ["거리(km)와 빠르기(시속 km)를 받아 걸리는 시간을 '시:분'으로 돌려준다. 전체를 분으로 바꿔 반올림하고, 분은 두 자리. 빠르기가 0 이하이면 '0:00'",
  [[[10,4],"2:30"],[[1,4],"0:15"]], [[[5,3],"1:40"],[[7,0],"0:00"],[[59.9,60],"1:00"]]],
 "shortage": ["가진 것 {이름: 개수}와 필요한 것 {이름: 개수}를 받아 모자라는 것만 {이름: 모자란 개수}로 돌려준다",
  [[[{"물":3},{"물":10,"라면":5}],{"물":7,"라면":5}],[[{"물":9},{"물":2}],{}]], [[[{},{"약":1}],{"약":1}],[[{"물":2},{"물":2}],{}]]],
 "expiring": ["식품 목록(각각 {'name','date'}, 날짜는 'YYYY-MM-DD'), 오늘 날짜, 날 수를 받아 유통기한이 오늘부터 그 날 수 안에 끝나는 식품 이름을 날짜가 이른 순서로 돌려준다. 이미 지난 것은 뺀다. 오늘과 마지막 날은 넣는다",
  [[[[{"name":"우유","date":"2026-01-05"},{"name":"캔","date":"2027-01-01"}],"2026-01-01",7],["우유"]],[[[],"2026-01-01",7],[]]],
  [[[[{"name":"a","date":"2026-03-02"},{"name":"b","date":"2026-02-27"},{"name":"c","date":"2026-02-20"}],"2026-02-27",3],["b","a"]],[[[{"name":"a","date":"2026-01-09"}],"2026-01-01",7],[]]]],
}
# ---------- 기본판: 미리 시험을 모두 통과시킨 답. AI 없이도 바로 쓸 수 있다 ----------
BASE = {
 "battery_hours": 'def battery_hours(m, v, w):\n    return round(m / 1000 * v / w, 1) if w > 0 else 0.0\n',
 "water_need": 'def water_need(p, d):\n    return 0 if p < 0 or d < 0 else p * d * 3\n',
 "to_morse": "M = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', '.- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.'.split()))\n\ndef to_morse(s):\n    return ' / '.join((' '.join((M[c] for c in w if c in M)) for w in s.upper().split()))\n",
 "distance_km": 'from math import sin, cos, asin, sqrt, radians\n\ndef distance_km(a, b, c, d):\n    a, b, c, d = map(radians, (a, b, c, d))\n    return round(2 * 6371 * asin(sqrt(sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2)), 1)\n',
 "food_days": "def food_days(f, p, k):\n    return 0 if p <= 0 or k <= 0 else int(sum((x['kcal'] * x['count'] for x in f)) // (p * k))\n",
 "add_times": "def add_times(l):\n    t = sum((int(x.split(':')[0]) * 60 + int(x.split(':')[1]) for x in l))\n    return f'{t // 60}:{t % 60:02d}'\n",
 "days_between": "from datetime import datetime\n\ndef days_between(a, b):\n    return abs((datetime.strptime(a, '%Y-%m-%d') - datetime.strptime(b, '%Y-%m-%d')).days)\n",
 "find_phones": "import re\n\ndef find_phones(s):\n    return list(dict.fromkeys(('-'.join(m) for m in re.findall('(010)[- ]?(\\\\d{4})[- ]?(\\\\d{4})', s))))\n",
 "split_bill": 'def split_bill(d):\n    if not d:\n        return {}\n    q = round(sum(d.values()) / len(d))\n    return {k: q - v for k, v in d.items()}\n',
 "pack_bag": "def pack_bag(l, w):\n    b = [0] * (w + 1)\n    for x in l:\n        for i in range(w, x['weight'] - 1, -1):\n            b[i] = max(b[i], b[i - x['weight']] + x['value'])\n    return b[w]\n",
 "pill_days": 'def pill_days(a, b):\n    return a // b if b > 0 else 0\n',
 "fuel_hours": 'def fuel_hours(a, b):\n    return round(a / b, 1) if b > 0 else 0.0\n',
 "convert_unit": "def convert_unit(v, a, b):\n    if a == b:\n        return v\n    return round({('km', 'mile'): v / 1.609344, ('mile', 'km'): v * 1.609344, ('kg', 'lb'): v / 0.45359237, ('lb', 'kg'): v * 0.45359237, ('C', 'F'): v * 9 / 5 + 32, ('F', 'C'): (v - 32) * 5 / 9}[a, b], 2)\n",
 "sort_schedule": "def sort_schedule(l):\n    return sorted(l, key=lambda x: tuple(map(int, x.split()[0].split(':'))))\n",
 "from_morse": "M = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', '.- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.'.split()))\nD = {v: k for k, v in M.items()}\n\ndef from_morse(s):\n    return ' '.join((''.join((D[c] for c in w.split())) for w in s.split(' / ')))\n",
 "nearest_place": "from math import sin, cos, asin, sqrt, radians\n\ndef nearest_place(a, b, l):\n\n    def d(x):\n        p, q, r, s = map(radians, (a, b, x['lat'], x['lon']))\n        return sin((r - p) / 2) ** 2 + cos(p) * cos(r) * sin((s - q) / 2) ** 2\n    return min(l, key=d)['name'] if l else ''\n",
 "split_ration": 'def split_ration(n, d):\n    return [n // d + (i < n % d) for i in range(d)] if d > 0 else []\n',
 "walk_time": "def walk_time(k, v):\n    t = round(k / v * 60) if v > 0 else 0\n    return f'{t // 60}:{t % 60:02d}'\n",
 "shortage": 'def shortage(a, b):\n    return {k: v - a.get(k, 0) for k, v in b.items() if v > a.get(k, 0)}\n',
 "expiring": "from datetime import date\n\ndef expiring(l, t, n):\n    t = date.fromisoformat(t)\n    return [x['name'] for x in sorted(l, key=lambda x: x['date']) if 0 <= (date.fromisoformat(x['date']) - t).days <= n]\n",
}
# 화면에 보일 이름과 칸 이름
LABEL = {"battery_hours":["배터리 시간","용량(mAh)","전압(V, 보통 3.7)","소비전력(W)"],"water_need":["필요한 물","사람 수","날 수"],"to_morse":["모스 부호로","영어 문장"],
 "distance_km":["두 곳 거리","위도 1","경도 1","위도 2","경도 2"],"food_days":["식량 버틸 날","식량 목록","사람 수","하루 kcal"],"add_times":["시간 더하기","시간 목록"],
 "days_between":["날짜 사이","날짜 1","날짜 2"],"find_phones":["번호 찾기","글"],"split_bill":["돈 나누기","낸 돈"],"pack_bag":["배낭 최고 가치","물건 목록","최대 무게"],
 "pill_days":["약 남은 날","약 개수","하루 개수"],"fuel_hours":["연료 시간","연료(L)","시간당 연료(L)"],"convert_unit":["단위 바꾸기","값","원래 단위","바꿀 단위"],
 "sort_schedule":["일정 정렬","일정 목록"],"from_morse":["모스 풀기","모스 부호"],"nearest_place":["가까운 곳","내 위도","내 경도","장소 목록"],"split_ration":["배급 나누기","개수","날 수"],
 "walk_time":["걷는 시간","거리(km)","시속(km)"],"shortage":["모자란 물건","가진 것","필요한 것"],"expiring":["유통기한","식품 목록","오늘 날짜","며칠 안"]}
# 웹페이지 문제. 스브르 화면이 열려 있을 때 그 안에서 채점한다
WEB = json.loads(r'''{
"web_hello":["버튼 #btn을 누르면 #out에 '안녕하세요'가 나온다. 누르기 전에는 #out이 비어 있다",[[[[["click","#btn"],["text","#out"]]],["안녕하세요"]],[[[["text","#out"]]],[""]]],[[[[["text","#out"],["click","#btn"],["click","#btn"],["text","#out"]]],["","안녕하세요"]],[[[["js","document.querySelector('#btn').tagName"]]],["BUTTON"]]],["인사 버튼"],"web"],
"web_count":["#n에 숫자 0이 보인다. #up을 누르면 1 늘고 #down을 누르면 1 줄지만 0보다 작아지지 않는다. #reset을 누르면 0이 된다",[[[[["text","#n"],["click","#up"],["click","#up"],["text","#n"]]],["0","2"]],[[[["click","#down"],["text","#n"]]],["0"]]],[[[[["click","#up"],["click","#up"],["click","#up"],["click","#down"],["text","#n"]]],["2"]],[[[["click","#up"],["click","#reset"],["text","#n"],["click","#up"],["text","#n"]]],["0","1"]]],["숫자 세기"],"web"],
"web_name":["입력 칸 #name에 이름을 적고 #go를 누르면 #out에 '안녕, 이름!'이 나온다. 이름의 앞뒤 빈칸은 없앤다. 비어 있으면 '이름을 적어 주세요'",[[[[["set","#name","민수"],["click","#go"],["text","#out"]]],["안녕, 민수!"]],[[[["click","#go"],["text","#out"]]],["이름을 적어 주세요"]]],[[[[["set","#name","  하나 "],["click","#go"],["text","#out"]]],["안녕, 하나!"]],[[[["set","#name","가"],["click","#go"],["set","#name","   "],["click","#go"],["text","#out"]]],["이름을 적어 주세요"]]],["이름 인사"],"web"],
"web_list":["입력 칸 #item에 적고 #add를 누르면 목록 #list에 li가 하나 늘고 입력 칸은 비워진다. 빈 글은 넣지 않는다. li를 누르면 그 li가 지워진다",[[[[["set","#item","물"],["click","#add"],["text","#list"],["js","document.querySelector('#item').value"]]],["물",""]],[[[["click","#add"],["js","document.querySelectorAll('#list li').length"]]],[0]]],[[[[["set","#item","가"],["click","#add"],["set","#item","나"],["click","#add"],["click","#list li"],["js","[...document.querySelectorAll('#list li')].map(x=>x.textContent.trim())"]]],[["나"]]],[[[["set","#item","  "],["click","#add"],["js","document.querySelectorAll('#list li').length"]]],[0]]],["할 일 목록"],"web"],
"web_card":["함수 cardValue(카드)를 만든다. 카드는 'A','2'~'10','J','Q','K' 글자다. A는 11, J·Q·K는 10, 나머지는 그 숫자를 돌려준다",[[[[["js","cardValue('A')"]]],[11]],[[[["js","cardValue('7')"],["js","cardValue('K')"]]],[7,10]]],[[[[["js","cardValue('10')"],["js","cardValue('2')"]]],[10,2]],[[[["js","cardValue('J')"],["js","cardValue('Q')"]]],[10,10]]],["카드 점수"],"web"],
"web_aces":["함수 countAces(카드 목록)를 만든다. 카드 글자 목록에 'A'가 몇 장 있는지 세어 돌려준다",[[[[["js","countAces(['A','K','A'])"]]],[2]],[[[["js","countAces(['5','10'])"]]],[0]]],[[[[["js","countAces([])"],["js","countAces(['A'])"]]],[0,1]],[[[["js","countAces(['A','A','A','A','2'])"],["js","countAces(['K','A'])"]]],[4,1]]],["A 세기"],"web"],
"web_high":["함수 highSum(카드 목록)를 만든다. A는 언제나 11, J·Q·K는 10, 나머지는 숫자로 모두 더해 돌려준다. 21을 넘어도 그대로 둔다. 빈 목록은 0",[[[[["js","highSum(['A','K'])"]]],[21]],[[[["js","highSum(['A','A','9'])"]]],[31]]],[[[[["js","highSum([])"],["js","highSum(['10','2'])"]]],[0,12]],[[[["js","highSum(['J','Q','K'])"],["js","highSum(['A','A','A'])"]]],[30,33]]],["그냥 더하기"],"web"],
"web_hand":["함수 handValue(카드 목록)를 만든다. A는 11, J·Q·K는 10, 나머지는 숫자로 더한다. 합이 21을 넘으면 A를 하나씩 1로 바꿔 21 이하가 되게 한다. 빈 목록은 0",[[[[["js","handValue(['A','K'])"]]],[21]],[[[["js","handValue(['A','A','9'])"]]],[21]],[[[["js","handValue(['K','Q','5'])"]]],[25]],[[[["js","handValue(['A','5','K'])"]]],[16]],[[[["js","handValue(['A','A','A'])"]]],[13]]],[[[[["js","handValue(['K','Q','5'])"],["js","handValue([])"]]],[25,0]],[[[["js","handValue(['A','5','K'])"],["js","handValue(['A','A','A'])"]]],[16,13]],[[[["js","handValue(['A','K','Q','5'])"],["js","handValue(['A','A','K','Q'])"]]],[26,22]],[[[["js","handValue(['A','2','K','9'])"],["js","handValue(['A','A','8','K'])"]]],[22,20]],[[[["js","handValue(['A','A','A','9'])"],["js","handValue(['A','A','A','K','8'])"]]],[12,21]]],["패 점수"],"web"],
"web_deck":["함수 makeDeck()을 만든다. 'A','2'~'10','J','Q','K' 13가지가 4장씩 모두 52장인 글자 목록을 돌려준다",[[[[["js","makeDeck().length"]]],[52]],[[[["js","makeDeck().filter(c=>c==='A').length"]]],[4]]],[[[[["js","makeDeck().filter(c=>c==='10').length"],["js","new Set(makeDeck()).size"]]],[4,13]],[[[["js","makeDeck().every(c=>typeof c==='string')"]]],[true]]],["카드 한 벌"],"web"],
"web_judge":["함수 judge(내 점수, 딜러 점수)를 만든다. 내가 21을 넘으면 '패', 아니고 딜러가 21을 넘으면 '승', 둘 다 아니면 큰 쪽이 이겨 '승' 또는 '패', 같으면 '무'",[[[[["js","judge(20,18)"]]],["승"]],[[[["js","judge(22,18)"],["js","judge(19,19)"]]],["패","무"]]],[[[[["js","judge(12,25)"],["js","judge(17,20)"]]],["승","패"]],[[[["js","judge(23,25)"],["js","judge(21,21)"]]],["패","무"]],[[[["js","judge(25,23)"],["js","judge(21,22)"]]],["패","승"]]],["승부 판정"],"web"],
"web_dealer":["함수 handValue(카드 목록)와 dealerPlay(딜러 카드 목록, 남은 카드 목록)를 만든다. dealerPlay는 점수가 17 이상이 될 때까지 남은 카드를 앞에서부터 한 장씩 받아, 받은 뒤의 딜러 카드 목록을 돌려준다. handValue는 A를 11로 세되 21을 넘으면 1로 센다",[[[[["js","dealerPlay(['10','6'],['5','2'])"]]],[["10","6","5"]]],[[[["js","dealerPlay(['K','7'],['2'])"]]],[["K","7"]]]],[[[[["js","dealerPlay(['2','3'],['4','5','6','7'])"]]],[["2","3","4","5","6"]]],[[[["js","dealerPlay(['A','5'],['K','2'])"],["js","dealerPlay(['A','6'],['3'])"]]],[["A","5","K","2"],["A","6"]]],[[[["js","dealerPlay(['A','5'],['K','Q','2'])"]]],[["A","5","K","Q"]]],[[[["js","dealerPlay(['A','A'],['K','6','2'])"]]],[["A","A","K","6"]]]],["딜러 차례"],"web"],
"web_bjdeal":["블랙잭 1단계, 나눠 주기. 카드 더미는 <script> 맨 바깥 변수 pile(카드 글자 목록, let pile=[])이고, 내 카드 me와 딜러 카드 de도 바깥 변수로 둔다. #deal을 누르면 me와 de를 비우고 pile 앞에서부터 나, 딜러, 나, 딜러 순서로 한 장씩 모두 네 장을 나눠 준다. #player에는 '카드 카드 (점수)' 꼴로 내 카드와 handValue 점수를, #dealer에는 '첫카드 ?'를 보여 준다",[[[[["js","pile = [\"10\", \"9\", \"K\", \"8\", \"2\"]; 0"],["click","#deal"],["text","#player"],["text","#dealer"]]],[0,"10 K (20)","9 ?"]],[[[["js","pile = [\"A\", \"5\", \"7\", \"K\"]; 0"],["click","#deal"],["text","#player"],["text","#dealer"],["js","pile.length"]]],[0,"A 7 (18)","5 ?",0]]],[[[[["js","pile = [\"A\", \"2\", \"A\", \"3\"]; 0"],["click","#deal"],["text","#player"],["text","#dealer"]]],[0,"A A (12)","2 ?"]],[[[["js","pile = [\"2\", \"3\", \"4\", \"5\", \"6\", \"7\", \"8\", \"9\"]; 0"],["click","#deal"],["click","#deal"],["text","#player"],["text","#dealer"]]],[0,"6 8 (14)","7 ?"]]],["블랙잭 1: 나눠 주기"],"web"],
"web_bjhit":["블랙잭 2단계, 더 받기. 카드 더미는 <script> 맨 바깥 변수 pile(카드 글자 목록, let pile=[])이고, 내 카드 me와 딜러 카드 de도 바깥 변수로 둔다. #deal을 누르면 me와 de를 비우고 pile 앞에서부터 나, 딜러, 나, 딜러 순서로 한 장씩 모두 네 장을 나눠 준다. #player에는 '카드 카드 (점수)' 꼴로 내 카드와 handValue 점수를, #dealer에는 '첫카드 ?'를 보여 준다. #hit를 누르면 나만 pile 앞에서 한 장 더 받아 #player를 새로 보여 준다. 21을 넘으면 #msg에 '패'가 나오고, 새로 나눠 주기 전까지 #hit는 아무 일도 하지 않는다. #deal을 누르면 #msg는 비워진다",[[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"10 6 K (26)","패"]],[[[["js","pile = [\"2\", \"9\", \"3\", \"8\", \"4\", \"5\"]; 0"],["click","#deal"],["click","#hit"],["click","#hit"],["text","#player"],["text","#dealer"],["text","#msg"]]],[0,"2 3 4 5 (14)","9 ?",""]],[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\", \"2\"]; 0"],["click","#deal"],["click","#hit"],["click","#hit"],["text","#player"]]],[0,"10 6 K (26)"]]],[[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\", \"2\", \"3\", \"4\", \"5\"]; 0"],["click","#deal"],["click","#hit"],["click","#deal"],["text","#player"],["text","#msg"]]],[0,"2 4 (6)",""]],[[[["js","pile = [\"A\", \"9\", \"6\", \"8\", \"9\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"A 6 9 (16)",""]],[[[["js","pile = [\"9\", \"2\", \"8\", \"3\", \"7\", \"4\", \"5\", \"6\"]; 0"],["click","#deal"],["click","#hit"],["click","#hit"],["click","#hit"],["text","#player"],["text","#msg"],["js","pile.length"]]],[0,"9 8 7 (24)","패",3]]],["블랙잭 2: 더 받기"],"web"],
"web_bjstand":["블랙잭 3단계, 멈추기. 카드 더미는 <script> 맨 바깥 변수 pile(카드 글자 목록, let pile=[])이고, 내 카드 me와 딜러 카드 de도 바깥 변수로 둔다. #deal을 누르면 me와 de를 비우고 pile 앞에서부터 나, 딜러, 나, 딜러 순서로 한 장씩 모두 네 장을 나눠 준다. #player에는 '카드 카드 (점수)' 꼴로 내 카드와 handValue 점수를, #dealer에는 '첫카드 ?'를 보여 준다. #hit를 누르면 나만 한 장 더 받고, 21을 넘으면 #msg에 '패'가 나오며 끝난다. #stand를 누르면 딜러가 dealerPlay처럼 17 이상이 될 때까지 pile 앞에서 받고, #dealer에 '카드 카드 (점수)'를, #msg에 judge 결과인 '승','패','무' 가운데 하나를 보여 주며 끝난다. 끝나면 새로 나눠 주기 전까지 #hit와 #stand는 아무 일도 하지 않는다. #deal을 누르면 #msg는 비워진다",[[[[["js","pile = [\"10\", \"9\", \"K\", \"8\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"9 8 (17)","승"]],[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"10 6 K (26)","패"]],[[[["js","pile = [\"10\", \"10\", \"7\", \"9\", \"2\", \"3\"]; 0"],["click","#deal"],["click","#stand"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"10 7 (17)","패"]]],[[[[["js","pile = [\"5\", \"10\", \"6\", \"6\", \"9\", \"K\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"5 6 9 (20)","10 6 K (26)","승"]],[[[["js","pile = [\"10\", \"10\", \"7\", \"9\", \"2\", \"3\"]; 0"],["click","#deal"],["click","#stand"],["text","#msg"],["click","#hit"],["text","#player"]]],[0,"패","10 7 (17)"]],[[[["js","pile = [\"10\", \"10\", \"8\", \"8\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#msg"],["click","#stand"],["text","#dealer"]]],[0,"무","10 8 (18)"]],[[[["js","pile = [\"10\", \"5\", \"9\", \"6\", \"7\", \"K\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"5 6 7 (18)","승"]],[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\", \"2\"]; 0"],["click","#deal"],["click","#hit"],["click","#stand"],["text","#player"],["text","#msg"]]],[0,"10 6 K (26)","패"]]],["블랙잭 3: 멈추기"],"web"],
"web_blackjack":["블랙잭 게임. 카드 더미는 바깥 변수 pile(카드 글자 목록, let pile=[])이다. #deal을 누르면 pile이 비어 있을 때만 52장을 섞어 넣고, 앞에서부터 나, 딜러, 나, 딜러 순서로 두 장씩 나눠 준다. #player에는 '카드 카드 (점수)' 꼴로 내 카드와 점수를, #dealer에는 게임 중에는 '첫카드 ?', 끝나면 '카드 카드 (점수)'를 보여 준다. #hit를 누르면 나만 한 장 더 받고 21을 넘으면 바로 끝난다. #stand를 누르면 딜러가 17 이상이 될 때까지 받고 끝난다. 끝나면 #msg에 '승','패','무' 가운데 하나가 나오고, 새 게임 전까지 #hit와 #stand는 아무 일도 하지 않는다. 게임 중에는 #msg가 비어 있다",[[[[["js","pile = [\"10\", \"9\", \"K\", \"8\", \"2\"]; 0"],["click","#deal"],["text","#player"],["text","#dealer"],["text","#msg"]]],[0,"10 K (20)","9 ?",""]],[[[["js","pile = [\"10\", \"9\", \"K\", \"8\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"9 8 (17)","승"]],[[[["js","pile = [\"10\", \"9\", \"6\", \"8\", \"K\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"10 6 K (26)","패"]]],[[[[["js","pile = [\"5\", \"10\", \"6\", \"6\", \"9\", \"K\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"5 6 9 (20)","10 6 K (26)","승"]],[[[["js","pile = [\"10\", \"10\", \"7\", \"9\", \"2\", \"3\"]; 0"],["click","#deal"],["click","#stand"],["text","#msg"],["click","#hit"],["text","#player"]]],[0,"패","10 7 (17)"]],[[[["js","pile = [\"A\", \"10\", \"5\", \"8\", \"K\", \"2\"]; 0"],["click","#deal"],["click","#hit"],["text","#player"],["click","#stand"],["text","#msg"]]],[0,"A 5 K (16)","패"]],[[[["click","#deal"],["js","pile.length"],["js","document.querySelector('#msg').textContent"]]],[48,""]],[[[["js","pile = [\"9\", \"10\", \"9\", \"8\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#msg"],["js","pile = [\"K\", \"9\", \"Q\", \"9\", \"3\"]; 0"],["click","#deal"],["text","#player"],["text","#msg"]]],[0,"무",0,"K Q (20)",""]],[[[["js","pile = [\"10\", \"5\", \"9\", \"6\", \"7\", \"K\", \"2\"]; 0"],["click","#deal"],["click","#stand"],["text","#dealer"],["text","#msg"]]],[0,"5 6 7 (18)","승"]],[[[["js","pile = [\"A\", \"10\", \"5\", \"8\", \"K\", \"Q\", \"2\"]; 0"],["click","#deal"],["click","#hit"],["click","#hit"],["text","#player"],["text","#msg"]]],[0,"A 5 K Q (26)","패"]]],["블랙잭"],"web"]
}''')
SEED.update(WEB)
# 연습 문제집: 처음에는 풀려 있지 않은 파이썬 문제. 틀렸다가 고쳐 맞히면 요령이 되고, 요령은 실력 시험에서 점수가 떨어지지 않아야 켜진다.
# 도구 화면에는 보이지 않는다. 실력 시험(EXAM) 문제와 겹치지 않게 둔다.
BOOK = {
 "wb_seconds": ["초를 받아 '시:분:초' 글자로 돌려준다. 분과 초는 두 자리로 맞춘다. 음수이면 '0:00:00'", [[[3661],"1:01:01"],[[59],"0:00:59"]], [[[0],"0:00:00"],[[-5],"0:00:00"],[[86400],"24:00:00"]], ["초를 시분초로"]],
 "wb_discount": ["가격(원)과 할인율(%)을 받아 할인된 가격을 10원 단위로 내림한 정수로 돌려준다. 할인율이 100 이상이면 0", [[[12345,10],11110],[[1000,0],1000]], [[[999,50],490],[[5000,100],0],[[5000,150],0],[[15,0],10]], ["할인 가격"]],
 "wb_initials": ["영어 이름(빈칸으로 나눈 낱말들)을 받아 낱말 첫 글자를 대문자로 이어 붙여 돌려준다. 빈 글이면 ''", [[["kim min su"],"KMS"],[[""],""]], [[["  ada   lovelace "],"AL"],[["x"],"X"]], ["머리글자"]],
 "wb_median": ["숫자 목록의 가운데 값을 돌려준다. 개수가 짝수이면 가운데 두 값의 평균. 빈 목록이면 0", [[[[3,1,2]],2],[[[1,2,3,4]],2.5]], [[[[]],0],[[[5]],5],[[[4,1,3,2,10,7]],3.5]], ["가운데 값"]],
 "wb_dupes": ["목록에서 두 번 이상 나온 값을 처음 나온 순서대로 한 번씩만 담아 돌려준다", [[[[1,2,1,3,2,1]],[1,2]],[[["a","b"]],[]]], [[[[]],[]],[[[3,3,3]],[3]],[[["b","a","a","b"]],["b","a"]]], ["겹친 값"]],
 "wb_weekday": ["'YYYY-MM-DD' 날짜를 받아 요일을 '월','화','수','목','금','토','일' 가운데 하나로 돌려준다", [[["2026-01-01"],"목"],[["2024-02-29"],"목"]], [[["2000-01-01"],"토"],[["2026-12-23"],"수"]], ["요일"]],
 "wb_vowels": ["영어 글에서 모음(a,e,i,o,u, 대소문자 모두)의 개수를 돌려준다", [[["Hello World"],3],[[""],0]], [[["AEIOU xyz"],5],[["rhythm"],0]], ["모음 세기"]],
 "wb_evens": ["시작과 끝 정수를 받아 그 사이(양 끝 포함)의 짝수만 더해 돌려준다. 시작이 끝보다 크면 두 값을 바꿔서 계산한다", [[[1,10],30],[[4,4],4]], [[[10,1],30],[[3,3],0],[[-4,2],-4]], ["짝수 합"]],
 "wb_pages": ["전체 개수와 한 쪽에 들어가는 개수를 받아 필요한 쪽 수를 돌려준다. 전체가 0 이하이면 0", [[[10,3],4],[[9,3],3]], [[[0,5],0],[[1,5],1],[[-3,2],0],[[100,7],15]], ["쪽 수"]],
 "wb_longest": ["글에서 가장 긴 낱말(빈칸으로 나눔)을 돌려준다. 길이가 같으면 먼저 나온 것. 빈 글이면 ''", [[["나는 사과를 좋아한다"],"좋아한다"],[[""],""]], [[["ab cd ef"],"ab"],[["  one   three  "],"three"]], ["가장 긴 낱말"]],
 "wb_vat": ["부가세가 들어간 금액(원)을 받아 [공급가, 부가세]를 정수로 돌려준다. 공급가는 금액을 1.1로 나눠 반올림한 값이고 부가세는 금액에서 공급가를 뺀 값", [[[11000],[10000,1000]],[[1000],[909,91]]], [[[0],[0,0]],[[5500],[5000,500]],[[999],[908,91]]], ["부가세 나누기"]],
 "wb_flatten": ["목록 안에 목록이 한 겹 들어 있을 수 있다. 한 줄로 펴서 돌려준다. 목록이 아닌 값은 그대로 둔다", [[[[1,[2,3],4]],[1,2,3,4]],[[[]],[]]], [[[[[1],[2],[]]],[1,2]],[[["a",["b"],"c"]],["a","b","c"]]], ["목록 펴기"]],
 "wb_mask": ["글에서 숫자만 세어 뒤 네 자리만 남기고 앞의 숫자는 모두 '*'로 바꾼다. 숫자가 아닌 글자는 그대로 둔다. 숫자가 네 개 이하이면 그대로 돌려준다", [[["010-1234-5678"],"***-****-5678"],[["1234"],"1234"]], [[["12-345"],"*2-345"],[[""],""],[["ab12345"],"ab*2345"]], ["번호 가리기"]],
 "wb_grade": ["점수를 받아 90 이상 'A', 80 이상 'B', 70 이상 'C', 60 이상 'D', 그 밖은 'F'를 돌려준다. 0보다 작거나 100보다 크면 '?'", [[[95],"A"],[[60],"D"]], [[[101],"?"],[[-1],"?"],[[79.5],"C"],[[0],"F"],[[100],"A"]], ["학점"]],
 "wb_common": ["두 목록에 모두 있는 값을 첫 목록의 순서대로, 겹치지 않게 돌려준다", [[[[1,2,2,3],[2,3,4]],[2,3]],[[[],[1]],[]]], [[[["b","a"],["a","b"]],["b","a"]],[[[1,1,1],[1]],[1]]], ["공통 값"]],
 "wb_hm": ["분을 받아 'N시간 M분' 글로 돌려준다. 시간이 0이면 'M분'만, 분이 0이면 'N시간'만 쓴다. 0이면 '0분'", [[[90],"1시간 30분"],[[45],"45분"]], [[[120],"2시간"],[[0],"0분"],[[61],"1시간 1분"]], ["시간과 분"]],
 "wb_caesar": ["영어 소문자 글과 밀 칸 수를 받아 각 글자를 알파벳에서 그만큼 뒤로 민 글을 돌려준다. z 다음은 a로 돌아간다. 소문자가 아닌 글자는 그대로 둔다", [[["abc",1],"bcd"],[["xyz",3],"abc"]], [[["a b!",26],"a b!"],[["hello",-1],"gdkkn"],[["",5],""]], ["글자 밀기"]],
 "wb_second": ["숫자 목록에서 서로 다른 값 가운데 두 번째로 큰 값을 돌려준다. 서로 다른 값이 두 개보다 적으면 None", [[[[3,1,3,2]],2],[[[5,5]],None]], [[[[]],None],[[[1,2]],1],[[[-1,-5,-1]],-5]], ["두 번째로 큰 값"]],
 "wb_chunks": ["목록과 크기를 받아 앞에서부터 그 크기만큼씩 나눈 목록들의 목록을 돌려준다. 마지막 묶음은 모자라도 된다. 크기가 1보다 작으면 빈 목록", [[[[1,2,3,4,5],2],[[1,2],[3,4],[5]]],[[[],3],[]]], [[[[1,2,3],0],[]],[[[1,2,3],5],[[1,2,3]]],[[["a","b"],1],[["a"],["b"]]]], ["묶음 나누기"]],
 "wb_palin": ["글에서 글자와 숫자만 남기고 대소문자를 무시했을 때 앞뒤가 같으면 True, 아니면 False. 남는 글자가 없으면 True", [[["A man, a plan"],False],[["Was it a car or a cat I saw?"],True]], [[[""],True],[["ab"],False],[["12 21"],True]], ["앞뒤 같은 글"]],
}
SEED.update(BOOK)
class Halt(Exception): """사용자에게 그대로 보여 줄 멈춤 안내"""
STOP, LINES = threading.Event(), []
def say(x="", end="\n"):
    """터미널에 쓰고, 버튼 화면에서도 볼 수 있게 남긴다."""
    print(x, end=end, flush=True)
    if LINES and LINES[-1][1] != "\n": LINES[-1] = [LINES[-1][0] + x, end]
    else: LINES.append([x, end])
    del LINES[:-200]
STYLES = {
 "바로": "가장 단순하고 정확한 함수를 쓴다.",
 "계획": "먼저 주석 두세 줄로 단계를 적고, 그대로 함수를 쓴다.",
 "검산": "보기의 입력을 머릿속으로 넣어 결과가 맞는지 따져 본 뒤 함수를 쓴다. 빈 값과 경계값도 처리한다.",
}

# ---------- 안전 검사 ----------
OKMOD = {"math","re","json","datetime","itertools","functools","collections","statistics","string","random","decimal","fractions","heapq","bisect","calendar","unicodedata"}
TYPING = {"List","Dict","Tuple","Optional","Union","Any","Set"}
BADNAME = {"open","exec","eval","compile","input","globals","locals","vars","getattr","setattr","delattr","breakpoint","help","exit","quit","attrgetter","methodcaller","get_type_hints","ForwardRef"}
BADATTR = (set(sys.stdlib_module_names) - OKMOD - {"copy","time","code","token","select"}) | BADNAME - {"compile"}

def unsafe(code, name):
    """문제가 있으면 까닭을, 없으면 빈 글자를 돌려준다."""
    try: tree = ast.parse(code)
    except SyntaxError as e: return f"문법 오류 {e.lineno}번째 줄: {e.msg}"
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            bad = [a.name for a in n.names if a.name not in OKMOD]
            if bad: return f"쓸 수 없는 모듈: {bad[0]}"
        elif isinstance(n, ast.ImportFrom):
            names = {a.name for a in n.names}
            if n.module == "typing" and names <= TYPING: continue
            if n.level or n.module not in OKMOD or names & BADATTR or any(x.startswith("_") or x == "*" for x in names):
                return f"쓸 수 없는 import: {n.module}"
        elif isinstance(n, ast.Name) and (n.id in BADNAME or n.id.startswith("__")): return f"쓸 수 없는 이름: {n.id}"
        elif isinstance(n, ast.Attribute) and (n.attr in BADATTR or n.attr.startswith("_") or re.match(r"(gi|cr|ag|tb|f)_", n.attr)):
            return f"쓸 수 없는 속성: {n.attr}"
        elif isinstance(n, ast.Match): return "match 문은 쓰지 않는다"
    if not any(isinstance(n, ast.FunctionDef) and n.name == name for n in tree.body): return f"함수 {name}이(가) 없다"
    return ""

# 따로 띄운 파이썬에서 돈다. 정답은 넘기지 않는다. 파일 쓰기·인터넷·다른 프로그램은 감시 고리가 바로 끊는다.
CHILD = r'''
import sys, json, os, io
import math, re, datetime, itertools, functools, collections, statistics, string, random, decimal, fractions, heapq, bisect, calendar, unicodedata, typing, _strptime
job = json.loads(sys.stdin.buffer.read()); out = sys.stdout; die = os._exit
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (job["limit"],)*2); resource.setrlimit(resource.RLIMIT_FSIZE, (0,0))
    if sys.platform == "linux" and "com.termux" not in sys.prefix: resource.setrlimit(resource.RLIMIT_AS, (2**30,)*2)
except Exception: pass
lib = os.path.dirname(os.__file__)
def hook(ev, a):
    if ev == "open":
        p, mode, flags = (tuple(a) + (0,0,0))[:3]
        if isinstance(p, str) and p.startswith(lib) and not (flags or 0) & 3: return
        die(77)
    if ev == "os.listdir" and str(a[0]).startswith(lib): return
    if ev.split(".")[0] in ("os","subprocess","socket","shutil","ctypes","signal","winreg","pty","urllib","tempfile","glob","pathlib"): die(77)
g = {"__name__": "skill"}; res = []
sys.stdout = sys.stderr = io.StringIO(); sys.addaudithook(hook)
try:
    exec(compile(job["code"], "<skill>", "exec"), g)
    for args in job["cases"]:
        try: res.append({"ok": json.loads(json.dumps(g[job["name"]](*args), ensure_ascii=False))})
        except Exception as e: res.append({"err": type(e).__name__ + ": " + str(e)[:150]})
except BaseException as e: res = [{"err": type(e).__name__ + ": " + str(e)[:150]}] * len(job["cases"])
out.buffer.write(json.dumps(res).encode()); out.flush()
'''
# ---------- 웹페이지 채점: 열려 있는 스브르 화면 안의 갇힌 틀(sandbox)에서 눌러 본다. 브라우저를 새로 띄우지 않는다 ----------
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:"
def is_web(t): return len(t) > 4 and t[4] == "web"
def sealed(code, test=False):
    """인터넷을 막는 규칙을 붙인다. 채점할 때만 함수 값을 읽을 수 있게 eval을 연다."""
    c = CSP.replace("script-src 'unsafe-inline'", "script-src 'unsafe-inline' 'unsafe-eval'") if test else CSP
    return f'<meta http-equiv="Content-Security-Policy" content="{c}">' + code
TESTER = r"""<script>(()=>{const E=[];addEventListener('error',e=>E.push(String(e.message).slice(0,130)+(e.lineno?' @'+e.lineno:'')));let N=0;window.__t=()=>{if(++N>3e5)throw Error('끝나지 않는 반복');return true};
const G=(0,eval),S=__STEPS__,q=i=>{const e=document.querySelector(i);if(!e)throw Error(i+' 이(가) 없다');return e},C=new MessageChannel(),W=t=>new Promise(f=>{const z=performance.now()+t;C.port1.onmessage=()=>performance.now()<z?C.port2.postMessage(0):f();C.port2.postMessage(0)});
addEventListener('load',async()=>{let r=[],m;await W(50);try{for(const [k,a,b] of S){N=0;if(k==='click')q(a).click();else if(k==='set'){const e=q(a);e.value=b;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}else if(k==='text')r.push(q(a).textContent.trim());else if(k==='js'){const v=G(a);r.push(v===undefined?null:v)}await W(20)}m={ok:JSON.parse(JSON.stringify(r))};if(E[0])m.e=E[0].slice(0,150)}catch(e){m={err:(E[0]||String(e.message)).slice(0,150)}}parent.postMessage({svr:m},'*')})})()</script>"""
def skip(s, i):
    """i가 글자·주석의 시작이면 그 끝 다음 자리를, 아니면 i를 돌려준다."""
    if s.startswith("//", i): j = s.find("\n", i); return len(s) if j < 0 else j
    if s.startswith("/*", i): j = s.find("*/", i); return len(s) if j < 0 else j + 2
    if s[i] in "'\"`":
        j = i + 1
        while j < len(s) and s[j] != s[i]: j += 2 if s[j] == "\\" else 1
        return j + 1
    return i
def guard_js(s):
    """while·for의 조건에 __t()를 끼워 끝나지 않는 반복을 끊는다. 꼴을 못 읽으면 그대로 둔다."""
    out, i = [], 0
    while i < len(s):
        j = skip(s, i)
        if j > i: out.append(s[i:j]); i = j; continue
        m = re.compile(r"(while|for)\s*\(").match(s, i) if i == 0 or not (s[i-1].isalnum() or s[i-1] in "_$.") else None
        if not m: out.append(s[i]); i += 1; continue
        a = k = m.end(); deep, semi = 1, []
        while k < len(s) and deep:
            j = skip(s, k)
            if j > k: k = j; continue
            c = s[k]; deep += (c in "([{") - (c in ")]}")
            if c == ";" and deep == 1: semi.append(k)
            k += 1
        if deep: out.append(s[i:]); break
        if m[1] == "while": out.append(s[i:a] + "__t()&&(" + s[a:k-1] + "))")
        elif len(semi) == 2: c = s[semi[0]+1:semi[1]]; c = c if c.strip() else ""; out.append(s[i:semi[0]+1] + "__t()" + (f"&&({c})" if c else "") + s[semi[1]:k])
        else: out.append(s[i:k])
        i = k
    return "".join(out)
def plain(js):
    """주석을 뺀 자바스크립트."""
    out, i = [], 0
    while i < len(js):
        j = skip(js, i)
        if j > i: out.append("" if js[i] == "/" else js[i:j]); i = j
        else: out.append(js[i]); i += 1
    return re.sub(r"\n\s*\n+", "\n", "".join(out))
def functions(code):
    """페이지의 스크립트에서 {함수 이름: 코드}를 뽑는다."""
    js = plain("\n".join(re.findall(r"(?is)<script\b[^>]*>(.*?)</script", code))); r = {}
    for m in re.finditer(r"\bfunction\s+(\w+)\s*\(", js):
        i, deep, seen = m.end() - 1, 0, False
        while i < len(js):
            j = skip(js, i)
            if j > i: i = j; continue
            deep += (js[i] in "([{") - (js[i] in ")]}"); seen = seen or js[i] == "{"; i += 1
            if seen and not deep: r[m[1]] = js[m.start():i]; break
    return r
def tested(t): return set(re.findall(r"\b([a-z]\w*)\(", " ".join(x[1] for c in t[1] + t[2] for x in c[0][0] if x[0] == "js"))) & set(re.findall(r"\b([a-z]\w*)\(", t[0]))
def scripts(code): return plain("\n".join(re.findall(r"(?is)<script\b[^>]*>(.*?)(?:</script|\Z)", code)) or code).strip()
def bare(code): return re.sub(r"(?is)<style\b.*?</style\s*>|<!--.*?-->", "", code)
def guard(code): return re.sub(r"(?is)(<script\b[^>]*>)(.*?)(</script\s*>|\Z)", lambda m: m[1] + guard_js(m[2]) + m[3], code)
class Desk:
    """채점할 페이지를 스브르 화면에 건네고 답을 기다리는 창구."""
    def __init__(self): self.c, self.job, self.n, self.res, self.waiting, self.seen = threading.Condition(), None, 0, {}, 0, 0
    def open(self): return self.waiting > 0 or time.time() - self.seen < 5
    def take(self, alive=lambda: True, wait=20):
        """화면이 닫히거나 새로 고쳐져 끊긴 연결에는 채점을 건네지 않는다."""
        end = time.time() + wait
        with self.c:
            self.waiting += 1
            try:
                while alive():
                    if self.job: j, self.job = self.job, None; self.seen = time.time(); return j
                    if time.time() >= end: self.seen = time.time(); break
                    self.c.wait(1)
                return {}
            finally: self.waiting -= 1
    def back(self, j):
        with self.c:
            if j and j["id"] == self.n and j["id"] not in self.res: self.job = j; self.c.notify_all()
    def give(self, i, m):
        with self.c:
            if i == self.n and i not in self.res: self.res[i] = m; self.c.notify_all()
    def ask(self, doc, limit=8):
        with self.c:
            self.n += 1; n = self.n; self.res = {}; self.job = {"id": n, "doc": doc}; self.c.notify_all()
            self.c.wait_for(lambda: n in self.res or STOP.is_set() and self.waiting == 0, limit); self.job = None; return self.res.get(n)
DESK = Desk()
NOPAGE = "웹 문제는 스브르 화면에서 채점합니다. 브라우저에서 스브르 화면을 열어 둔 채로 다시 시작해 주세요."
def run_web(code, stepsets):
    js = lambda x: json.dumps(x, ensure_ascii=False).replace("<", "\\u003c"); raw = re.sub(r"(?i)<!doctype[^>]*>", "", code); body = guard(raw); out, late = [], 0
    for st in stepsets:
        if late >= 2: out.append({"err": "페이지가 답하지 않음"}); continue
        # 채점 줄은 페이지 앞에 넣는다. 틀이 갇혀 있어 스브르 화면이나 인터넷에는 손댈 수 없다
        head = "<!DOCTYPE html><html><head><meta charset=utf-8>" + sealed(TESTER.replace("__STEPS__", js(st)), True) + "</head>"; doc = head + body; m = None
        for _ in range(3):  # 화면을 새로 고치는 틈에 놓칠 수 있어 한 번 더 건넨다
            if not DESK.open(): time.sleep(3)
            if not DESK.open(): raise Halt(NOPAGE)
            m = DESK.ask(doc)
            if m and body != raw and "SyntaxError" in str(m): body = raw; doc = head + raw; continue  # 안전장치를 끼우다 문법이 깨졌을 수 있어 원래 글로 다시 본다
            if m: break
        for k in ("e", "err"):  # 줄 번호를 그 줄의 글로 바꿔 준다
            z = re.search(r" @(\d+)$", str((m or {}).get(k, "")))
            if z: ls = raw.split("\n"); q = int(z[1]) - 1 - head.count("\n"); m[k] = m[k][:z.start()] + (f" (틀린 줄: {ls[q].strip()[:80]})" if 0 <= q < len(ls) and ls[q].strip() else "")
        late += not m; out.append(m if isinstance(m, dict) and ("ok" in m) != ("err" in m) else {"err": "페이지가 답하지 않음"})
    return out

def execute(code, name, argsets):
    why = unsafe(code, name)
    if why: return [{"err": why}] * len(argsets)
    job = json.dumps({"code": code, "name": name, "cases": argsets, "limit": LIMIT}).encode()
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "LD_LIBRARY_PATH", "LD_PRELOAD") if k in os.environ}
    with tempfile.TemporaryDirectory() as d:
        try: p = subprocess.run([sys.executable, "-I", "-c", CHILD], input=job, capture_output=True, timeout=LIMIT + 4, cwd=d, env=env)
        except subprocess.TimeoutExpired: return [{"err": "시간 초과(끝나지 않는 반복일 수 있음)"}] * len(argsets)
    if p.returncode == 77: return [{"err": "막힌 동작(파일·인터넷·프로그램 실행)"}] * len(argsets)
    try:
        r = json.loads(p.stdout); assert len(r) == len(argsets); return r
    except Exception: return [{"err": "실행 중 멈춤"}] * len(argsets)

def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool): return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)
    if type(a) != type(b): return False
    if isinstance(a, list): return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict): return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b

def doing(steps, want=None):
    """채점 순서를 AI가 읽을 글로 바꾼다. want가 있으면 읽은 자리마다 나와야 할 값을 붙인다."""
    f = {"click": lambda a: f"{a[0]} 누르기", "set": lambda a: f"{a[0]}에 '{a[1]}' 적기", "text": lambda a: f"{a[0]}의 글자", "js": lambda a: a[0]}; out, w = [], iter(want or [])
    for x in steps:
        if x[0] == "js" and x[1].endswith("; 0"): out.append(x[1][:-3] + " 로 바꾸기"); next(w, None); continue
        out.append(f[x[0]](x[1:]) + (f" 은(는) {json.dumps(next(w), ensure_ascii=False)}" if want is not None and x[0] in ("text", "js") else ""))
    return " → ".join(out)
def differ(steps, want, got):
    """처음으로 어긋난 자리만 짚는다."""
    reads = [i for i, x in enumerate(steps) if x[0] in ("text", "js")]
    for i, w, g in zip(reads, want, got):
        if not same(g, w): return f"{doing(steps[:i+1])} 은(는) {json.dumps(w, ensure_ascii=False)} 이어야 하는데 {json.dumps(g, ensure_ascii=False)} 이 나왔다"
    return "답의 개수가 다르다"
def grade(code, name, task):
    """(맞은 수, 전체 수, AI에게 알려 줄 틀린 점). 숨긴 시험은 내용을 알려 주지 않는다."""
    shown, hidden = task[1:3]
    w = is_web(task); res = run_web(code, [c[0][0] for c in shown + hidden]) if w else execute(code, name, [c[0] for c in shown + hidden]); good, notes = 0, []
    for i, (r, (args, want)) in enumerate(zip(res, shown + hidden)):
        if "ok" in r and same(r["ok"], want): good += 1; continue
        if i < len(shown):
            if w: notes.append(differ(args[0], want, r["ok"]) + (f" (스크립트 오류: {r['e']})" if r.get("e") else "") if "ok" in r else f"{doing(args[0], want)} 이어야 하는데 오류: {r['err']}"); continue
            call = ", ".join(map(repr, args))
            notes.append(f"{name}({call}) 은 {want!r} 이어야 하는데 " + (f"{r['ok']!r} 이 나왔다" if "ok" in r else f"오류: {r['err']}"))
        else: notes.append("숨긴 시험에서 " + (f"오류: {r['err']}" if "err" in r else "답이 틀렸다. 설명의 조건과 경계값을 다시 확인하라"))
    return good, len(res), list(dict.fromkeys(notes))[:3]

# ---------- 저장 ----------
def load_tasks():
    HOME.mkdir(parents=True, exist_ok=True); SKILLS.mkdir(exist_ok=True)
    if not TASKS.exists(): save_tasks(SEED)
    raw = TASKS.read_bytes()
    if not LOCK.exists() or LOCK.read_text() != hashlib.sha256(raw).hexdigest():
        raise Halt(f"시험 문제 파일이 바뀌었습니다. 채점을 믿을 수 없어 멈춥니다.\n직접 고친 것이면 이 파일을 지우고 다시 켜세요: {TASKS}")
    t = json.loads(raw); plain_ = any(k in t for k in SEED if k not in WEB and k not in BOOK)  # 기본 문제를 일부러 비워 둔 PC에는 다시 넣지 않는다(연습 문제집은 어느 PC에나 넣는다)
    new = {k: v for k, v in SEED.items() if k not in t and (plain_ or k in WEB or k in BOOK)}
    if new: t.update(new); save_tasks(t)
    for n in BASE:
        if t.get(n) == SEED[n] and not current(n): keep(n, BASE[n])
    return t
def save_tasks(t):
    raw = json.dumps(t, ensure_ascii=False, indent=1).encode(); TASKS.write_bytes(raw); LOCK.write_text(hashlib.sha256(raw).hexdigest())
LK, IO = threading.RLock(), threading.RLock()  # LK: 읽고 고쳐 쓰는 일 전체, IO: 파일 하나
def patient(f):
    """윈도우는 다른 곳에서 잠깐 연 파일을 거부한다(백신·동기화 앱 포함). 조금 기다렸다 다시 한다."""
    for i in range(20):
        try: return f()
        except PermissionError:
            if i == 19: raise
            time.sleep(.05)
def locked(f):
    @functools.wraps(f)
    def g(*a, **k):
        with LK: return f(*a, **k)
    return g
def load(p, empty):
    try:
        with IO: return json.loads(patient(lambda: p.read_text(encoding="utf-8")))
    except (OSError, ValueError): return empty
@locked
def setconf(**k): c = load(CONF, {}); c.update(k); store(CONF, c)
def store(p, d):
    """쓰다가 꺼져도 파일이 깨지지 않게 옆에 쓰고 바꿔치기한다."""
    t = p.with_suffix(".tmp"); x = json.dumps(d, ensure_ascii=False, indent=1)
    with IO: patient(lambda: t.write_text(x, encoding="utf-8")); patient(lambda: t.replace(p))
def versions(name): return sorted(SKILLS.glob(name + ".v*.py"), key=lambda p: int(p.stem.split(".v")[1]))
def current(name):
    v = versions(name); return v[-1].read_text(encoding="utf-8") if v else None
def keep(name, code):
    v = versions(name); n = int(v[-1].stem.split(".v")[1]) + 1 if v else 1
    (SKILLS / f"{name}.v{n}.py").write_text(code, encoding="utf-8"); return n
def log(**k):
    with LOG.open("a", encoding="utf-8") as f: f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), **k}, ensure_ascii=False) + "\n")
def logs(): return [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()] if LOG.exists() else []

# ---------- AI ----------
def head():
    """묻는 글에 붙일 머리말. 내장 엔진에는 켤 때 만든 열쇠를 함께 보낸다."""
    return {"Content-Type": "application/json", **({"Authorization": "Bearer " + ENG["key"]} if ENG.get("url") == URL else {})}
def revive(e):
    """묻다가 끊겼는데 내가 켠 내장 엔진이 죽어 있으면 다시 켠다. 켰으면 True."""
    r = getattr(e, "reason", e)
    if not ENG or ENG.get("url") != URL or isinstance(e, urllib.error.HTTPError) or not isinstance(r, ConnectionError) or engine_ok(ENG): return False
    say("AI가 꺼져 있어 다시 켭니다."); engine_up(); return True
def api(path, body=None, timeout=900):
    for again in (True, False):
        rq = urllib.request.Request(URL + path, json.dumps(body).encode() if body else None, head())
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=timeout) as r: return json.load(r)
        except (urllib.error.URLError, ConnectionError) as e:
            if not (again and revive(e)): raise
def models():
    """켜져 있으면 모델 목록, 꺼져 있으면 None. 바빠서 늦는 것은 꺼진 것으로 보지 않고 기다린다."""
    for _ in range(10):
        try: return [m["id"] for m in api("/models", timeout=30).get("data") or []]
        except TimeoutError: say("AI가 바빠 기다리는 중입니다...")
        except urllib.error.URLError as e:
            if not isinstance(e.reason, TimeoutError): return None
            say("AI가 바빠 기다리는 중입니다...")
        except OSError: return None
    raise Halt("AI가 오래 답하지 않습니다. svr을 완전히 껐다 켜 주세요.")
def ollama():
    """윈도우는 설치 직후 PATH에 없을 수 있어 설치 폴더도 찾아본다."""
    p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return shutil.which("ollama") or (str(p) if os.name == "nt" and p.exists() else None)
# 내장 엔진(llama.cpp의 llama-server): svr 폴더의 engine에 들어 있으면 Ollama 대신 쓴다. 이 PC 안에서만 열고 켤 때마다 새 열쇠를 건다
ENGINE, GGUF, ENGSTATE, ENG, ENGLOCK = HOME / "engine", HOME / "models", HOME / "engine.json", {}, threading.RLock()
ENGARGS = ["-c", "8192", "-np", "1", "--sleep-idle-seconds", "300", "--cache-ram", "0", "--load-mode", "none", "--offline", "--no-webui"]  # 읽는 폭 8192, 한 번에 하나씩, 5분 안 쓰면 메모리에서 내림, 지난 질문을 쌓아 두지 않음, 모델을 메모리에 한 벌만 올림(파일 연결 방식은 두 벌이 되어 0.8GB를 더 씀), 인터넷과 자체 화면은 끔
def engine_exe():
    p = ENGINE / ("llama-server.exe" if os.name == "nt" else "llama-server"); return [str(p)] if p.is_file() else None
def blob(model):
    """Ollama가 받아 둔 모델 파일(GGUF)을 다시 받지 않고 찾는다."""
    if not model: return None
    root = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models"); name, _, tag = str(model).partition(":"); ps = [x for x in name.split("/") if x not in ("", ".", "..")]
    ps = (["registry.ollama.ai", "library"] if len(ps) == 1 else ["registry.ollama.ai"] if len(ps) == 2 else []) + ps
    try:
        m = json.loads(root.joinpath("manifests", *ps, tag or "latest").read_text(encoding="utf-8"))
        d = next(l["digest"] for l in m["layers"] if l["mediaType"] == "application/vnd.ollama.image.model")
        f = root / "blobs" / d.replace(":", "-"); return f if re.fullmatch(r"sha256:[0-9a-f]{64}", d) and f.is_file() else None
    except (OSError, ValueError, KeyError, TypeError, StopIteration): return None
def gguf(c=None):
    """내장 엔진에 물릴 모델 파일과 부를 이름. 설정 gguf, svr 폴더의 models, Ollama가 받아 둔 파일 순으로 찾는다. 없으면 None."""
    c = load(CONF, {}) if c is None else c; p = c.get("gguf"); m = os.environ.get("SVR_MODEL") or c.get("model")
    if p and Path(p).is_file(): return Path(p), c.get("gguf_name") or Path(p).stem
    fs = sorted(GGUF.glob("*.gguf")) if GGUF.is_dir() else []
    if fs: return fs[0], fs[0].stem
    b = blob(m); return (b, m) if b else None
def adopt():
    """Ollama가 받아 둔 모델 파일을 svr 폴더의 models로 복사하고 그것을 쓰게 한다. 그 뒤에는 Ollama를 지워도 된다. 이름은 그대로 둔다."""
    c = load(CONF, {}); m = os.environ.get("SVR_MODEL") or c.get("model"); b = blob(m)
    if not b: return "Ollama가 받아 둔 모델 파일을 찾지 못했습니다."
    GGUF.mkdir(exist_ok=True); d = GGUF / (re.sub(r"[^\w.-]+", "_", str(m).split("/", 1)[-1]) + ".gguf")
    if not d.exists() or d.stat().st_size != b.stat().st_size: t = d.with_suffix(".part"); shutil.copyfile(b, t); t.replace(d)
    setconf(gguf=str(d), gguf_name=m); return f"모델 파일을 svr 폴더로 가져왔습니다: {d.name} ({d.stat().st_size / 1e9:.1f}GB)"
def engine_on():
    """내장 엔진과 모델 파일이 있고, 다른 서버를 따로 정하지 않았으면 내장 엔진을 쓴다. 설정 engine을 false로 두면 쓰지 않는다."""
    return "SVR_URL" not in os.environ and load(CONF, {}).get("engine", True) is not False and bool(engine_exe()) and bool(gguf())
def engine_ok(s, key=None):
    """적어 둔 주소의 엔진이 이 열쇠로 답하는가."""
    try:
        rq = urllib.request.Request(s["url"][:-3] + "/props", headers={"Authorization": "Bearer " + (key or s["key"])})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=20) as r: return r.status == 200
    except (OSError, KeyError, ValueError, TypeError): return False
def engine_mine(s):
    """내가 켠 엔진인가: 내 열쇠로는 답하고 틀린 열쇠로는 답하지 않아야 한다. 그 자리에 다른 프로그램이 떠 있으면 건드리지 않는다."""
    return bool(s.get("key")) and engine_ok(s) and not engine_ok(s, "x" + s["key"][1:])
def engine_down(s=None):
    """켜 둔 내장 엔진을 꺼서 메모리를 비우고, 끈 수를 돌려준다. 내가 켠 것(손잡이가 있거나 내 열쇠로 답하는 것)만 끈다."""
    global URL
    with ENGLOCK:
        s = load(ENGSTATE, {}) if s is None else s; p = ENG.get("p") if ENG.get("pid") == s.get("pid") else None; n = 0
        try:
            if p is not None:
                if p.poll() is None: p.kill(); p.wait(15); n = 1
            elif s.get("pid") and engine_mine(s): os.kill(int(s["pid"]), 15); n = 1
        except (OSError, ValueError, subprocess.SubprocessError): pass
        if ENGSTATE.exists(): store(ENGSTATE, {})
        if ENG.get("url") == URL: URL = URL0
        ENG.clear(); return n
def free_mem():
    """지금 쓸 수 있는 메모리(바이트). 윈도우가 아니거나 알 수 없으면 None."""
    if os.name != "nt": return None
    try:
        import ctypes
        class M(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "avail", "tp", "ap", "tv", "av", "ext")]
        m = M(); m.n = ctypes.sizeof(M); return int(m.avail) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
    except Exception: return None
def engine_up():
    """내장 엔진이 켜져 있게 하고 주소와 열쇠를 맞춘다. 모델 파일이나 쓸 코어 수가 달라졌으면 껐다 켠다."""
    global URL
    with ENGLOCK:
        (f, name), t, s = gguf(), cores(), load(ENGSTATE, {})
        if s.get("file") == str(f) and s.get("t") == t and engine_mine(s):
            if ENG.get("pid") != s.get("pid"): ENG.clear(); ENG.update(s)
            URL = s["url"]; return
        engine_down(s); need, t0 = f.stat().st_size + 300 * 2 ** 20, time.time()
        while DOOR["n"] and (free_mem() or need) < need:  # 바깥 문의 물음에 답하려는데 메모리가 모자라면(다른 프로그램이 두뇌를 쓰는 중) 비워질 때까지 기다린다. 억지로 켜면 PC가 느려진다
            if time.time() - t0 > DOORSET["mem_wait"]: raise Halt("지금은 컴퓨터의 메모리가 모자라 답하지 못합니다. 조금 뒤에 다시 물어봐 주세요.")
            time.sleep(2)
        say("AI를 켜는 중입니다...")
        with socket.socket() as k: k.bind(("127.0.0.1", 0)); port = k.getsockname()[1]
        key = hashlib.sha256(os.urandom(32)).hexdigest()[:40]
        cmd = engine_exe() + ["-m", str(f), "--alias", str(name), "--host", "127.0.0.1", "--port", str(port), "--api-key", key] + ENGARGS + (["-t", str(t)] if t else [])
        try:
            with (HOME / "engine.log").open("wb") as lg: p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=lg, stderr=subprocess.STDOUT, cwd=str(ENGINE if ENGINE.is_dir() else HOME), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e: raise Halt(f"AI(내장 엔진)를 켜지 못했습니다: {type(e).__name__}")
        s = {"pid": p.pid, "url": f"http://127.0.0.1:{port}/v1", "key": key, "file": str(f), "t": t}; store(ENGSTATE, s); ENG.update(s, p=p)
        for _ in range(240):  # 모델을 메모리에 올리는 동안 기다린다
            if p.poll() is not None: break
            if engine_ok(s): URL = s["url"]; return
            time.sleep(1)
        code = p.poll(); engine_down(s)  # 0xC0000135: 윈도우에 Visual C++ 실행 도구(DLL)가 없을 때
        raise Halt("AI(내장 엔진)에 필요한 윈도우 파일이 없어 켜지지 않습니다. install.cmd를 다시 실행해 주세요." if code in (3221225781, -1073741515) else "AI(내장 엔진)가 켜지지 않습니다. svr 폴더의 engine.log를 확인해 주세요.")
def brain(chat=False):
    if engine_on(): engine_up()
    elif ENG: engine_down()
    ids = models()
    if ids is None:
        if ENG: raise Halt("AI(내장 엔진)가 답하지 않습니다. svr을 완전히 껐다 켜 주세요.")
        exe = ollama()
        if not exe: raise Halt("AI를 찾지 못했습니다. 설치 안내를 먼저 따라 해 주세요." if not engine_exe() else "AI 모델 파일을 찾지 못했습니다. svr 폴더의 models에 .gguf 파일을 넣어 주세요.")
        say("AI를 켜는 중입니다..."); subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "OLLAMA_VULKAN": "0"}, start_new_session=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(30):
            time.sleep(1); ids = models()
            if ids is not None: break
        else: raise Halt("AI가 켜지지 않습니다. 새 창에서 ollama serve 를 실행해 보세요.")
    pick = load(CONF, {}).get("chat_model" if chat else "model")
    m = os.environ.get("SVR_CHAT_MODEL" if chat else "SVR_MODEL") or (pick if pick in ids else None) or next((x for x in ids if ("coder" in x) != chat), ids[0] if ids else None)
    if not m: raise Halt("받아 둔 AI가 없습니다. 실행: ollama pull qwen2.5-coder:3b")
    return m
def rest():
    """연습 중에는 생각한 시간만큼 쉬어 CPU 열과 전력을 절반쯤으로 낮춘다."""
    while DOOR["n"] and not STOP.is_set(): time.sleep(1)  # 바깥 문으로 온 물음이 있으면 그 답이 끝날 때까지 다음 문제를 미룬다
    t = JOB.get("last"); JOB["last"] = time.time()
    if JOB.get("gentle") and t: STOP.wait(min(60, max(5, time.time() - t))); JOB["last"] = time.time()
def quiet(c=None):
    """조용히 연습을 켰는가. 회사 PC 판에서 쓰던 설정 cpu(0과 1 사이)만 있으면 켠 것으로 본다."""
    c = load(CONF, {}) if c is None else c; f = c.get("cpu")
    return bool(c["quiet"]) if "quiet" in c else type(f) in (int, float) and 0 < f < 1
def cores():
    """조용히 연습을 켜면 쓸 코어 수(진짜 코어의 절반), 끄면 0."""
    if not quiet(): return 0
    if "cores" not in JOB:
        try: JOB["cores"] = int(subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum"], capture_output=True, text=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip())
        except (OSError, ValueError, subprocess.TimeoutExpired): JOB["cores"] = (os.cpu_count() or 2) // 2
    return max(1, JOB["cores"] // 2)
def llm(body):
    """조용히 연습 중이고 Ollama면 코어 수를 정할 수 있는 창구로 묻는다. 답은 같은 꼴로 돌려준다."""
    n = cores()
    if not n or not URL.endswith(":11434/v1"): return api("/chat/completions", body)
    b = {"model": body["model"], "stream": False, "think": False, "options": {"temperature": body["temperature"], "num_predict": body["max_tokens"], "num_thread": n}, "messages": body["messages"]}
    if "response_format" in body: b["format"] = body["response_format"]["json_schema"]["schema"]
    return native(b)
def unthink(s): return re.sub(r"<think>.*?(</think>|\Z)", "", s, flags=re.S).strip()
def ask(model, prompt, temp, web=False, fn=False):
    rest(); r = chat_long(model, prompt, temp, int(web)) if web and not fn and URL.endswith(":11434/v1") else llm({"model": model, "temperature": temp, "max_tokens": int(web) if web else 700, "reasoning_effort": "none", "messages": [
        {"role": "system", "content": "너는 자바스크립트 함수를 정확하게 쓰는 프로그래머다. 코드 블록 하나만 답한다." if fn else "너는 HTML 파일 하나로 도는 웹페이지를 정확하게 쓰는 프로그래머다. 코드 블록 하나만 답한다." if web else "너는 파이썬 함수를 정확하게 쓰는 프로그래머다. 코드 블록 하나만 답한다."}, {"role": "user", "content": prompt}]})
    JOB["cut"] = r["choices"][0].get("finish_reason") == "length"
    s = unthink(r["choices"][0]["message"].get("content") or ""); m = re.search(r"```(?:python|py|html|javascript|js)?\s*\n(.*?)(?:```|\Z)", s, re.S)
    c = (m[1] if m else s).strip(); return (f"<script>\n{c}\n</script>" if fn and "<script" not in c.lower() else c) + "\n"
def chat_long(model, prompt, temp, n):
    b = {"model": model, "stream": False, "think": False, "options": {"temperature": temp, "num_predict": n, "num_ctx": 8192}, "messages": [{"role": "system", "content": "너는 HTML 파일 하나로 도는 웹페이지를 정확하게 쓰는 프로그래머다. 코드 블록 하나만 답한다."}, {"role": "user", "content": prompt}]}
    if cores(): b["options"]["num_thread"] = cores()
    return native(b)
def native(b):
    for _ in (0, 1):
        rq = urllib.request.Request(URL[:-3] + "/api/chat", json.dumps(b).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=900) as f: r = json.load(f); break
        except urllib.error.HTTPError as e:  # 생각 끄기를 모르는 모델이면 빼고 다시 묻는다
            if e.code != 400 or "think" not in b: raise
            b.pop("think")
    return {"choices": [{"message": r["message"], "finish_reason": "length" if r.get("done_reason") == "length" else "stop"}]}
def clean(code, name):
    """시험용 print·실행 줄을 떼고 함수와 상수만 남긴다."""
    try: t = ast.parse(code)
    except SyntaxError: return code
    t.body = [n for n in t.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign))]
    return ast.unparse(t) + "\n" if t.body else code
def size(code): return sum(1 for _ in ast.walk(ast.parse(code)))

def pick_style(hist, avoid=()):
    """잘 통하던 방식을 더 자주 고르되, 덜 써 본 방식도 가끔 써 본다."""
    rows = [h for h in hist if h["kind"] == "try"]
    def score(s):
        r = [h["pass"] for h in rows if h["style"] == s]
        return 9 if not r else sum(r) / len(r) + math.sqrt(math.log(len(rows) + 1) / len(r)) * .5
    return max([s for s in STYLES if s not in avoid] or STYLES, key=score)
def similar(name, desc, tasks):
    """이미 성공한 도구 가운데 설명이 가장 비슷한 것 하나를 본보기로 쓴다."""
    grams = lambda s: {s[i:i+2] for i in range(len(s) - 1)}
    a = grams(desc); web = is_web(tasks[name])
    if web:
        have, need = {}, tested(tasks[name])
        kin = sorted((n for n in tasks if n != name and is_web(tasks[n]) and tested(tasks[n]) and current(n) and near(tasks[n][0], desc) > .2), key=lambda n: -near(tasks[n][0], desc))[:3] if need else []
        flat = lambda c: re.sub(r"\s+", "", c); use = [n for n in tasks if n != name and is_web(tasks[n]) and tested(tasks[n]) and current(n) and (tested(tasks[n]) & set(re.findall(r"[a-z]\w*", desc)) or name == "web_blackjack" or n in kin)]
        codes = {n: functions(current(n)) for n in use}; own = {x: codes[n][x] for n in use for x in tested(tasks[n]) if x in codes[n]}
        for n in use:  # 스스로 통과시킨 함수 가운데 이 문제에 쓰일 것만 짧게 보여 준다
            fs, todo, take = codes[n], list(tested(tasks[n])), []
            while todo:
                x = todo.pop()
                if x in fs and x not in take: take.append(x); todo += [y for y in fs if re.search(rf"\b{y}\(", fs[x])]
            new = {x: f"{x}_{n[4:]}" for x in take if x not in tested(tasks[n]) and (x in own and flat(own[x]) != flat(fs[x]) or x in have and flat(have[x]) != flat(fs[x]))}
            for x in take:
                c = re.sub(r"if\s*\([^(){}]*\)\s*\{\s*\}(?!\s*else)", "", fs[x])
                for old, nw in new.items(): c = re.sub(rf"\b{old}\b", nw, c)
                have.setdefault(new.get(x, x), c)
        prev = [n for n in list(tasks)[:list(tasks).index(name)] if n.startswith("web_b") and current(n)] if name.startswith("web_b") else []
        if prev:
            page = bare(current(prev[-1])).strip(); have = {x: c for x, c in have.items() if x not in functions(page)}
            return f"\n네가 바로 앞 단계에서 만들어 통과시킨 페이지(여기에 이어서 만든다):\n```html\n{page[:6000]}\n```\n" + ("더 쓸 수 있는, 네가 통과시킨 함수:\n```js\n" + "\n".join(have.values())[:3500] + "\n```\n" if have else "")
        if have: return "\n네가 전에 만들어 통과시킨 함수(그대로 가져다 써도 된다):\n```js\n" + "\n".join(have.values())[:3500] + "\n```\n"
        if need: return ""
        r = sorted((n for n in tasks if n != name and is_web(tasks[n]) and not tested(tasks[n]) and current(n)), key=lambda n: -near(tasks[n][0], desc))[:1]
        return "".join(f"\n네가 전에 통과시킨 '{label(n, tasks[n])[0]}'(다른 문제이니 필요한 방법만 참고):\n```html\n{bare(current(n)).strip()[:1500]}\n```\n" for n in r)
    best = max((n for n in tasks if n != name and not is_web(tasks[n]) and current(n)), key=lambda n: len(a & grams(tasks[n][0])) / (len(a | grams(tasks[n][0])) or 1), default=None)
    return f"\n전에 통과한 비슷한 함수:\n```python\n{current(best)[:900]}```\n" if best else ""
def past_errors(hist):
    e = [n for h in hist if h["kind"] == "try" and not h["pass"] for n in h.get("notes", []) if "오류" in n]
    e = list(dict.fromkeys(re.sub(r".*오류: ?", "", x)[:80] for x in reversed(e)))[:2]
    return "\n전에 자주 낸 오류(되풀이하지 말 것): " + " / ".join(e) + "\n" if e else ""

def shape(code):
    """빈칸·주석·변수 이름만 다른 코드를 같은 답으로 본다."""
    try: t = ast.parse(code)
    except SyntaxError: return re.sub(r"\s+", "", code)
    ids = {}
    for n in ast.walk(t):
        if isinstance(n, ast.arg): n.arg = ids.setdefault(n.arg, f"v{len(ids)}")
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store): ids.setdefault(n.id, f"v{len(ids)}")
    for n in ast.walk(t):
        if isinstance(n, ast.Name): n.id = ids.get(n.id, n.id)
    return ast.dump(t)
DATA = HOME / "train" / "attempts.jsonl"
def testkey(task): return hashlib.sha256(json.dumps(task[:3], ensure_ascii=False).encode()).hexdigest()[:16]
def collect(**k):
    """나중에 두뇌를 훈련할 때 쓸 자료. 여기에 문제가 생겨도 연습은 멈추지 않는다."""
    try:
        with IO: DATA.parent.mkdir(exist_ok=True); f = DATA.open("a", encoding="utf-8"); f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), **k}, ensure_ascii=False) + "\n"); f.close()
    except OSError as e: say(f"  훈련 자료를 적지 못함: {e}")
def collected(): return [json.loads(x) for x in DATA.read_text(encoding="utf-8").splitlines() if x.strip()] if DATA.exists() else []
def training_rows():
    """훈련에 써도 되는 것만: 지금 시험 기준으로 통과한 답. 시험이 바뀐 뒤의 옛 답과 같은 답은 뺀다."""
    tasks, seen, out = load_tasks(), set(), []
    for r in collected() + jsonl(OTHERS):
        k = (r["task"], shape(r["answer"]))
        if r["pass"] and r["task"] in tasks and r["tests"] == testkey(tasks[r["task"]]) and k not in seen: seen.add(k); out.append(r)
    return out
SHARE, OTHERS, SEEN = HOME / "share", HOME / "train" / "others.jsonl", HOME / "train" / "seen.json"
# 올리기 전에 거르는 것: 전자우편 주소, 사용자 폴더 경로, 컴퓨터 이름, 열쇠처럼 보이는 글
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}|[A-Za-z]:\\+Users\\+|/(?:home|Users)/\w|gh[opsu]_\w{20,}|github_pat_\w+|sk-[\w-]{20,}" + "".join("|" + re.escape(x) for x in {os.environ.get("COMPUTERNAME", "")} if len(x) > 4), re.I)
def git(*a, timeout=60):
    gh = (HOME / "tools/gh/bin/gh.exe").as_posix(); exe = HOME / "tools/git/cmd/git.exe"
    cmd = [str(exe) if exe.exists() else shutil.which("git") or "git", "-C", str(SHARE), "-c", "core.autocrlf=false", "-c", "core.quotepath=false", "-c", "user.name=svr", "-c", "user.email=svr@localhost", "-c", "credential.helper=", "-c", f"credential.helper=!'{gh}' auth git-credential", *a]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode: raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:])
    return r.stdout.decode("utf-8", "replace").strip()
@locked
def device():
    """컴퓨터 이름 대신 쓰는 무작위 이름표."""
    c = load(CONF, {})
    if not c.get("device"): c["device"] = os.urandom(4).hex(); store(CONF, c)
    return c["device"]
def jsonl(p):
    """한 줄이 깨져 있어도 나머지는 읽는다."""
    out = []
    for x in p.read_text(encoding="utf-8", errors="replace").splitlines() if p.exists() else []:
        try: d = json.loads(x)
        except ValueError: continue
        if isinstance(d, dict): out.append(d)
    return out
def share_in():
    """다른 PC의 결과를 받는다. 인터넷이 없으면 그냥 넘어간다."""
    if not (SHARE / ".git").exists(): return absorb() if CLOUDIN.is_dir() else None  # 깃허브로 나누지 않아도, 클라우드에서 받아 둔 다른 PC의 답은 다시 채점해 받는다
    try: git("pull", "--rebase", "--quiet")
    except (OSError, subprocess.SubprocessError) as e: say(f"다른 PC의 결과를 지금은 받지 못했습니다(나중에 다시 합칩니다): {str(e)[:150]}")
    if not load(CONF, {}).get("main"):  # 문제와 시험은 중심 PC가 정한 것을 따른다
        try: new = json.loads((SHARE / "tasks.json").read_text(encoding="utf-8")); mine = load_tasks(); assert isinstance(new, dict) and all(isinstance(t, list) and len(t) >= 4 for t in new.values()); save_tasks({**new, **{n: t for n, t in mine.items() if n not in new}})
        except (OSError, ValueError, AssertionError): pass
    absorb()
def absorb(limit=40):
    """받은 답을 여기서 다시 채점한다. 통과했다는 말만 믿지 않는다."""
    tasks, seen, got, kept = load_tasks(), set(load(SEEN, [])), 0, 0; me = device(); SEEN.parent.mkdir(exist_ok=True)
    for f in sorted((SHARE / "devices").glob("*.jsonl")) + sorted(CLOUDIN.glob("*.jsonl")):  # 깃허브로 받은 것과 클라우드(D1)에서 받은 것
        if f.stem == me: continue
        for r in jsonl(f):
            n, a = r.get("task"), r.get("answer")
            if not r.get("pass") or n not in tasks or not isinstance(a, str) or len(a) > 40000 or r.get("tests") != testkey(tasks[n]): continue
            h = hashlib.sha256(f"{n}{r['tests']}{a}".encode()).hexdigest()[:20]
            if h in seen: continue
            if got >= limit or STOP.is_set() or (is_web(tasks[n]) and not DESK.open()): store(SEEN, sorted(seen)); return
            g = grade(a, n, tasks[n]); got += 1; seen.add(h)
            if g[0] != g[1]: continue
            kept += 1
            with IO:
                with OTHERS.open("a", encoding="utf-8") as o: o.write(json.dumps({**{k: r.get(k) for k in ("t", "task", "tests", "model", "web", "style", "prompt", "answer", "good", "total")}, "pass": True, "from": f.stem}, ensure_ascii=False) + "\n")
            if not current(n): keep(n, a); say(f"  다른 PC가 푼 '{label(n, tasks[n])[0]}'을 다시 채점해 받음")
    store(SEEN, sorted(seen))
    if got: say(f"다른 PC의 답 {got}개를 다시 채점해 {kept}개를 받았습니다.")
def share_out():
    """이 PC의 결과를 올린다. 이 PC의 파일만 쓰므로 서로 덮어쓰지 않는다."""
    if not (SHARE / ".git").exists(): return
    rows, skipped = [], 0
    for r in jsonl(DATA):
        x = json.dumps(r, ensure_ascii=False)
        if PRIVATE.search(x): skipped += 1
        else: rows.append(x)
    f = SHARE / "devices" / f"{device()}.jsonl"; f.parent.mkdir(exist_ok=True); f.write_bytes(("\n".join(rows) + "\n").encode()); files = [f.relative_to(SHARE).as_posix()]
    if load(CONF, {}).get("main"):
        for n in ("tasks.json", "svr.py", "check.ps1"):
            if (HOME / n).exists() and not PRIVATE.search((HOME / n).read_text(encoding="utf-8")): shutil.copyfile(HOME / n, SHARE / n); files.append(n)
            else: say(f"  {n}은 올리지 않음(없거나 개인 정보로 보이는 글이 있음)")
    if skipped: say(f"  개인 정보로 보이는 글이 있어 답 {skipped}개는 올리지 않음")
    try:
        git("add", "--", *files)
        if git("status", "--porcelain", "--untracked-files=no"): git("commit", "--quiet", "-m", f"{device()}: 연습 결과 {len(rows)}개", "--", *files)
        for i in range(2):
            try: git("push", "--quiet", "origin", "HEAD"); break
            except OSError:
                if i: raise
                git("pull", "--rebase", "--quiet")
        say(f"결과를 올렸습니다(답 {len(rows)}개).")
    except (OSError, subprocess.SubprocessError) as e: say(f"지금은 올리지 못했습니다(다음 연습 뒤 다시 올립니다): {str(e)[:150]}")
def best_of(name, task):
    """지금까지 가장 잘한 답. 시험이 바뀌었으면 옛 점수는 믿을 수 없어 쓰지 않는다."""
    b = load(HOME / "best" / f"{name}.json", {}); return b if b.get("tests") == json.dumps(task[:3], ensure_ascii=False) else None
def save_best(name, b): (HOME / "best").mkdir(exist_ok=True); store(HOME / "best" / f"{name}.json", b)
FIXES = 6  # 같은 답을 이만큼 고쳐도 나아지지 않으면 한동안 새로 쓰기만 한다
def solve(model, name, tasks, end):
    """틀린 점을 알려 주고 고치게 한다. 같은 답이나 같은 틀린 점이 되풀이되면 그 코드를 버리고 다른 방법으로 새로 쓰게 한다."""
    desc, shown = tasks[name][:2]; code, notes, seen, stuck, wrong = None, [], set(), 0, []
    web = is_web(tasks[name]); params = len(shown[0][0]); ex = "\n".join("- " + doing(a[0], w) for a, w in shown) if web else "\n".join(f"{name}({', '.join(map(repr, a))}) -> {w!r}" for a, w in shown)
    before = sum(h["kind"] == "try" and h["task"] == name and not h["pass"] for h in logs())
    for i in range(TRIES):
        if time.time() > end or STOP.is_set(): return False
        base = best_of(name, tasks[name]) if web else None; fix = bool(base and base["good"] and base["fixes"] < FIXES and (before + i) % 3)
        if web: code, notes, stuck = (base["code"], base["notes"], 0) if fix else (None, [], 0)
        hist = logs(); used = [h["style"] for h in hist if h["kind"] in ("try", "repeat") and h["task"] == name][-2:] if i or before else []
        style = pick_style(hist, used)
        p = f"파이썬 함수 `{name}`을 써라. 인자는 {params}개를 순서대로 받는다.\n할 일: {desc}\n보기:\n{ex}\n방법: {STYLES[style]}\n표준 모듈({', '.join(sorted(OKMOD))})만 쓰고 파일·인터넷·input은 쓰지 않는다.\n"
        if web: p = f"웹페이지 하나를 써라. HTML 파일 하나에 <style>과 <script>를 모두 넣는다.\n할 일: {desc}\n이렇게 채점한다:\n{ex}\n함수와 변수는 <script> 맨 바깥에 둔다. 외부 파일·인터넷·import·alert·prompt는 쓰지 않는다. {'화면은 필요 없으니 <script> 하나에 함수만 쓴다.' if tested(tasks[name]) else '꾸미기(style)는 다섯 줄을 넘기지 않는다.'} 짧게 쓰고, 설명과 긴 주석 없이 완성된 HTML만 답한다.\n"
        fn = web and bool(tested(tasks[name]))
        if fn: p = f"자바스크립트 함수를 써라.\n할 일: {desc}\n이렇게 채점한다:\n{ex}\n방법: {STYLES[style]}\nHTML과 화면은 쓰지 않는다. 받은 목록은 바꾸지 말고 필요하면 복사해서 쓴다. 필요한 함수를 모두 담아 짧게, 설명 없이 자바스크립트 코드만 답한다.\n"
        if stuck: p += "\n전에 쓴 답은 이렇게 틀렸다:\n- " + "\n- ".join(notes) + "\n그 답은 버렸다. 틀린 줄을 어떻게 바꿀지 주석 한 줄로 먼저 적고, 전과 다른 방법으로 처음부터 써라.\n"
        elif code: p += f"\n방금 쓴 코드:\n```{'js' if fn else 'html' if web else 'python'}\n{scripts(code)[:3000] if fn else bare(code).strip()[:4500] if web else code[:1500]}```\n틀린 점:\n- " + "\n- ".join(notes) + "\n" + (f"이 코드는 시험 {base['total']}개 가운데 {base['good']}개를 맞혔다. 맞는 부분은 그대로 두고 틀린 부분만 고친 전체 코드를 다시 써라.\n" + (similar(name, desc, tasks) if tested(tasks[name]) or not name.startswith("web_b") else "") if fix else "틀린 까닭을 고친 전체 함수를 다시 써라.\n")
        else: p += similar(name, desc, tasks) + past_errors([h for h in hist if h.get('task') in tasks and is_web(tasks[h['task']]) == web])
        p += tips(desc)
        say(f"  {i+1}번째 시도({f'{base["good"]}/{base["total"]} 답 고치기' if fix else style}) ", end=""); t = time.time(); temp = min(1.0, .1 + .25 * i + .2 * stuck + (.2 if before else 0)) if not fix else min(.9, .2 + .12 * base['fixes'])
        code = ask(model, p, temp, 1000 if fn else 2400, fn) if web else clean(ask(model, p, temp), name)
        if fix: base['fixes'] += 1; save_best(name, base)
        if shape(code) in seen or (fix and shape(code) == shape(base['code'])):
            stuck += 1; say(f"같은 답이라 버림 ({time.time()-t:.0f}초)"); log(kind="repeat", task=name, n=i + 1, style=style); continue
        seen.add(shape(code)); last = notes; good, total, notes = grade(code, name, tasks[name]); ok = good == total
        if web and not ok and JOB.get('cut'): notes = ['답이 너무 길어 중간에 잘렸다. 주석과 꾸미기를 빼고 훨씬 짧게 써라'] + notes[:2]
        stuck = stuck + 1 if notes == last and not ok else 0
        if web and not ok and good and not JOB.get("cut") and (not base or good > base["good"] or (good == base["good"] and not fix and base["fixes"] >= FIXES)):
            save_best(name, {"tests": json.dumps(tasks[name][:3], ensure_ascii=False), "good": good, "total": total, "notes": notes, "code": code, "fixes": 0})
        say(f"{good}/{total} {'통과' if ok else '실패'} ({time.time()-t:.0f}초)")
        log(kind="try", task=name, n=i + 1, style=style, fix=fix, model=model, good=good, total=total, notes=notes, **{"pass": ok})
        collect(task=name, tests=testkey(tasks[name]), model=model, web=web, fix=fix, style=style, prompt=p, answer=code, cut=bool(JOB.get('cut')), good=good, total=total, notes=notes, **{'pass': ok})
        if ok:
            say(f"  저장: {keep(name, code)}판")
            if web: (HOME / "web").mkdir(exist_ok=True); (HOME / "web" / f"{name}.html").write_text("<!DOCTYPE html><meta charset=utf-8>" + sealed(re.sub(r"(?i)<!doctype[^>]*>", "", code)), encoding="utf-8")
            if wrong and not web: learn(desc, wrong, code)
            return True
        if web: (HOME / "last_fail").mkdir(exist_ok=True); (HOME / "last_fail" / f"{name}.html").write_text(code, encoding="utf-8")
        wrong = [x for x in notes if not x.startswith("숨긴")][:1] or wrong
    return False
def polish(model, name, tasks):
    old = current(name); say("  더 단순하게 다듬기 ", end="")
    new = clean(ask(model, f"이 함수는 이미 맞다. 결과를 바꾸지 말고 더 짧고 단순하게 고쳐라. 함수 이름 `{name}`은 그대로 둔다.\n할 일: {tasks[name][0]}\n```python\n{old}```", .4), name)
    good, total, _ = grade(new, name, tasks[name]); better = good == total and size(new) <= size(old) * .95
    say(f"나아짐, {keep(name, new)}판 저장" if better else "나아지지 않아 버림"); log(kind="polish", task=name, better=better)

# ---------- 스스로 발전하기 ----------
# 실력 시험: 연습에 쓰지 않는 문제. 틀려도 요령으로 배우지 않아야 점수가 진짜 실력이 된다.
EXAM = {
 "ex_run": ["글자 목록에서 같은 글자가 잇따라 나온 가장 긴 길이를 돌려준다. 비어 있으면 0", [[[["a","a","b"]],2],[[[]],0]], [[[["a","b","b","b","a"]],3],[[["x"]],1]]],
 "ex_round": ["금액(원)을 100원 단위로 올림한 정수를 돌려준다. 0 이하이면 0", [[[1230],1300],[[500],500]], [[[1],100],[[-50],0],[[9901],10000]]],
 "ex_minutes": ["'시:분' 시작과 끝을 받아 지난 분을 정수로 돌려준다. 끝이 시작보다 이르면 다음 날로 본다", [[["09:00","10:30"],90],[["23:30","00:15"],45]], [[["8:05","8:05"],0],[["12:00","11:59"],1439]]],
 "ex_words": ["글에서 낱말(빈칸으로 나눔)마다 나온 횟수를 세어 많이 나온 낱말부터 이름 목록으로 돌려준다. 횟수가 같으면 가나다순", [[["b a b"],["b","a"]],[[""],[]]], [[["나 가 다"],["가","나","다"]],[["x y y x z"],["x","y","z"]]]],
 "ex_change": ["금액(원)을 500, 100, 50, 10원 동전으로 가장 적게 바꿀 때 동전 개수를 돌려준다. 10원 미만은 버린다", [[[660],4],[[5],0]], [[[1000],2],[[990],10],[[0],0]]],
 "ex_merge": ["[시작, 끝] 구간 목록을 받아 겹치거나 맞닿은 것을 합쳐 시작 순서로 돌려준다", [[[[[1,3],[2,5]]],[[1,5]]],[[[]],[]]], [[[[[6,8],[1,2],[2,4]]],[[1,4],[6,8]]],[[[[1,9],[2,3]]],[[1,9]]]]],
 "ex_digits": ["글에 있는 숫자 글자를 모두 더한 정수를 돌려준다. 숫자가 없으면 0", [[["a1b2"],3],[["없음"],0]], [[["99"],18],[["2026년 1월"],11]]],
 "ex_avg": ["숫자 목록에서 가장 큰 값과 가장 작은 값을 하나씩 뺀 평균을 소수 첫째 자리로 반올림한다. 숫자가 3개보다 적으면 0.0", [[[[1,2,9]],2.0],[[[5,5]],0.0]], [[[[10,20,30,40]],25.0],[[[1,1,2,2,9]],1.7]]],
 # 8판에서 늘린 여덟 문제. 같은 두뇌도 잴 때마다 한두 문제씩 흔들려서, 문제가 여덟 개뿐이면 나아진 것과 흔들린 것을 가릴 수 없었다
 "ex_age": ["'YYYY-MM-DD' 생일과 기준 날짜를 받아 만 나이를 정수로 돌려준다. 기준 날짜에 생일이 아직 지나지 않았으면 한 살 적다", [[["2000-05-10","2026-05-09"],25],[["2000-05-10","2026-05-10"],26]], [[["2024-02-29","2025-02-28"],0],[["1990-12-31","2026-01-01"],35]]],
 "ex_camel": ["빈칸이나 밑줄(_)로 나뉜 영어 낱말들을 받아 첫 낱말은 소문자로, 나머지 낱말은 첫 글자만 대문자로 바꿔 붙인 글을 돌려준다", [[["hello world"],"helloWorld"],[["my_file name"],"myFileName"]], [[[""],""],[["ONE two"],"oneTwo"],[["  a__b "],"aB"]]],
 "ex_bill": ["[이름, 가격, 개수] 목록을 받아 가격×개수의 합계를 정수로 돌려준다. 개수가 0 이하인 줄은 뺀다", [[[[["빵",1500,2],["물",800,1]]],3800],[[[]],0]], [[[[["a",100,-1],["b",50,3]]],150],[[[["x",999,0]]],0]]],
 "ex_overlap": ["두 구간 [시작, 끝]이 겹치는 길이를 돌려준다. 겹치지 않으면 0", [[[[1,5],[3,8]],2],[[[1,2],[3,4]],0]], [[[[0,10],[2,3]],1],[[[5,6],[6,9]],0],[[[3,8],[1,5]],2]]],
 "ex_rank": ["점수 목록을 받아 각 점수의 등수 목록을 돌려준다. 가장 높은 점수가 1등이고, 같은 점수는 같은 등수이며 그다음 등수는 건너뛴다", [[[[90,80,90,70]],[1,3,1,4]],[[[]],[]]], [[[[50]],[1]],[[[1,2,3]],[3,2,1]],[[[5,5,5]],[1,1,1]]]],
 "ex_ampm": ["'시:분'(24시간)을 받아 '오전 H:MM' 또는 '오후 H:MM'으로 돌려준다. 0시는 오전 12시, 12시는 오후 12시로 쓴다", [[["09:05"],"오전 9:05"],[["13:30"],"오후 1:30"]], [[["00:00"],"오전 12:00"],[["12:00"],"오후 12:00"],[["23:59"],"오후 11:59"]]],
 "ex_squeeze": ["글에서 이어진 빈칸을 하나로 줄이고 앞뒤 빈칸을 없앤 글을 돌려준다", [[["  a   b  "],"a b"],[[""],""]], [[["x"],"x"],[["a b  c   d"],"a b c d"],[["   "],""]]],
 "ex_steps": ["숫자 목록에서 바로 앞의 값보다 커진 횟수를 돌려준다. 값이 하나 이하이면 0", [[[[1,2,2,3]],2],[[[5]],0]], [[[[]],0],[[[3,2,1]],0],[[[1,5,2,6,3,7]],3]]],
}
# 스스로 고치면 위험한 주제. 연습 문제로 만들지 않는다.
DANGER = re.compile("약|복용|의료|응급|치료|환자|혈압|혈당|체온|대피|독|감전|방사|소독|식중독|수혈|임신|아기|의사|병")
grams = lambda s: {s[i:i+2] for i in range(len(s) - 1)}
def near(a, b): a, b = grams(a), grams(b); return len(a & b) / (len(a | b) or 1)
def tips(desc):
    """지금 문제와 비슷한 요령을 두 개까지 붙인다. 시험을 통과한 것(또는 시험 중인 것)만 쓴다."""
    r = sorted((x for x in load(LESSONS, []) if x["on"] and near(x["about"], desc) > .08), key=lambda x: -near(x["about"], desc))[:2]
    return "\n전에 배운 요령:\n- " + "\n- ".join(x["tip"] for x in r) + "\n" if r else ""
def learn(desc, wrong, code):
    """고쳐서 맞힌 문제를 요령 후보로 남긴다. 시험에서 점수가 떨어지지 않아야 켜진다."""
    ls = load(LESSONS, []); tip = f"'{desc[:70]}' 문제에서 이렇게 틀렸다가 고쳤다: {wrong[0][:200]}. 맞은 답:\n{code[:500]}"
    if any(x["about"] == desc for x in ls): return
    ls.append({"about": desc, "tip": tip, "from": "연습", "on": False, "tested": False}); store(LESSONS, ls[-200:]); say("  요령 후보로 적어 둠")
def exam(model, stop=lambda: STOP.is_set()):
    """시험 점수. 도중에 멈추면 None. 문제마다 한 번만, 늘 같은 조건으로 푼다."""
    good = 0
    for n, t in EXAM.items():
        if stop(): return None
        ex = "\n".join(f"{n}({', '.join(map(repr, a))}) -> {w!r}" for a, w in t[1])
        p = f"파이썬 함수 `{n}`을 써라. 인자는 {len(t[1][0][0])}개를 순서대로 받는다.\n할 일: {t[0]}\n보기:\n{ex}\n표준 모듈({', '.join(sorted(OKMOD))})만 쓰고 파일·인터넷·input은 쓰지 않는다.\n" + tips(t[0])
        g = grade(clean(ask(model, p, 0), n), n, t); good += g[0] == g[1]; say("O" if g[0] == g[1] else "X", end="")
    say(f"  {good}/{len(EXAM)}"); return good
def score(model, why):
    say(f"[실력 시험] {why} ", end=""); g = exam(model)
    if g is None: say("  멈춰서 이번 점수는 버림"); return None
    s = load(SCORES, []); s.append({"t": time.strftime("%Y-%m-%d %H:%M"), "model": model, "good": g, "total": len(EXAM), "why": why}); store(SCORES, s[-500:]); return g
def try_lessons(model):
    """새 요령을 켜고 시험을 봐서, 점수가 떨어지면 도로 끈다."""
    ls = load(LESSONS, []); new = [x for x in ls if not x["tested"]][:5]
    if not new: return
    old = next((s["good"] for s in reversed(load(SCORES, [])) if s["model"] == model and s.get("total") == len(EXAM)), None)  # 문제 수가 다르던 때의 점수와는 견주지 않는다
    if old is None: old = score(model, "처음 실력")
    if old is None: return
    for x in new: x["on"] = True
    store(LESSONS, ls); now = score(model, f"새 요령 {len(new)}개")
    keepit = now is not None and now >= old
    for x in new: x["on"], x["tested"] = keepit, now is not None
    store(LESSONS, ls)
    if now is None: return
    if not keepit: s = load(SCORES, []); s[-1]["why"] += "(버림)"; s.append({**s[-1], "good": old, "why": "되돌린 뒤"}); store(SCORES, s)
    say(f"  새 요령 {len(new)}개 " + ("채택" if keepit else "버림") + f" ({old} → {now})"); log(kind="lesson", ok=keepit, old=old, now=now)
STEPS = ["바꾸기", "합치기", "새로 내기"]; UP, READY = 3, 3  # 단계마다 3번 성공하면 다음 단계, 푼 문제가 3개 쌓이면 문제 내기 시작
def step(hist):
    """문제 내기 단계(0~2). 성공이 쌓이면 올라가고, 한 단계에서 잇따라 10번 실패하면 한 단계 내려간다."""
    lv = ok = bad = 0
    for h in hist:
        if h["kind"] != "invent" or h.get("step") is None: continue
        if h["ok"]: ok, bad = ok + 1, 0
        else: bad += 1
        if ok >= UP and lv < 2: lv, ok, bad = lv + 1, 0, 0
        elif bad >= 10 and lv: lv, ok, bad = lv - 1, 0, 0
    return lv
FORM = {"type": "json_schema", "json_schema": {"name": "task", "strict": True, "schema": {"type": "object", "required": ["title", "desc", "fields", "inputs"], "properties": {
    "title": {"type": "string"}, "desc": {"type": "string"}, "fields": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "string"}},
    "inputs": {"type": "array", "minItems": 5, "maxItems": 5, "items": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"anyOf": [{"type": "number"}, {"type": "string"}, {"type": "array", "items": {"anyOf": [{"type": "number"}, {"type": "string"}]}}]}}}}}}}
def model_problem(tasks, pr):
    """본보기로 쓸 문제들: 이미 푼 할 일과 스스로 내서 통과한 문제."""
    r = [{"title": label(n, t)[0], "desc": t[0], "fields": label(n, t)[1:] or [f"입력{i+1}" for i in range(len(t[1][0][0]))], "inputs": [c[0] for c in t[1] + t[2]][:5]} for n, t in tasks.items() if current(n) and not is_web(t)]
    return r + [{"title": x["title"], "desc": x["desc"], "fields": x["fields"], "inputs": [c[0] for c in x["cases"]][:5]} for x in pr]
def check_problem(s, known):
    """(문제, 틀린 점). 틀린 점은 다시 낼 때 그대로 알려 준다."""
    try: d = json.loads(s[s.index("{"):s.rindex("}") + 1]); d = {"title": str(d["title"]).strip()[:30], "desc": str(d["desc"]).strip()[:300], "fields": [str(x)[:30] for x in d["fields"]], "inputs": d["inputs"]}
    except Exception: return None, "JSON 하나로 답하지 않았다"
    n, ins = len(d["fields"]), d["inputs"]
    if isinstance(ins, list) and ins and all(isinstance(a, list) for a in ins) and len({len(a) for a in ins}) == 1 and 1 <= len(ins[0]) <= 4 and len(ins[0]) != n:  # 입력 이름 개수만 어긋난 것은 입력에 맞춘다(작은 두뇌가 자주 틀린다)
        n = len(ins[0]); d["fields"] = (d["fields"] + [f"입력{i+1}" for i in range(len(d["fields"]), n)])[:n]
    if not d["title"] or len(d["desc"]) <= 10: return None, "이름이나 설명이 너무 짧다"
    if not n or not isinstance(d["inputs"], list) or len(d["inputs"]) < 4 or not all(isinstance(a, list) and len(a) == n for a in d["inputs"]): return None, f"fields가 {n}개면 inputs의 묶음마다 값도 {n}개여야 하고, 묶음은 4개 이상이어야 한다"
    if len({json.dumps(a) for a in d["inputs"]}) < 4: return None, "입력이 서로 같다. 서로 다른 입력을 넣어라"
    if DANGER.search(d["title"] + d["desc"]): return None, "의료·안전 주제는 다루지 않는다"
    if any(d["title"] == x["title"] or near(d["desc"], x["desc"]) > .8 for x in known): return None, "이미 있는 문제와 거의 같다. 하는 일을 분명히 다르게 바꿔라"
    return d, ""
def topic(tasks):
    """새 연습 문제의 주제. settings.json의 topic에 적으면 그것을 쓴다."""
    return load(CONF, {}).get("topic") or ("생활에 쓸모 있는 작은 계산이다: 시간, 돈, 단위, 거리, 목록 정리." if any(n in SEED and n not in WEB and n not in BOOK for n in tasks) else "글자가 나오는 짧은 세로 영상(릴스)이다: 글 다듬기, 장면 나누기, 시간, 글자 크기, 위치, 색, 움직임.")
def invent(model, tasks):
    """스스로 문제를 낸다. 따로 짠 답 셋이 모두 같을 때만 '연습용'으로 두고, 틀리면 까닭을 듣고 두 번까지 다시 낸다."""
    pr = load(PRACTICE, []); known = model_problem(tasks, pr); hist = logs(); lv = step(hist)
    if not known: return False
    base = random.sample(known, min(2 if lv == 1 else 1, len(known))); show = lambda x: json.dumps(x, ensure_ascii=False)
    todo = ["아래 문제를 조금 바꿔 새 문제를 내라. 규칙이나 돌려줄 값을 하나만 바꾼다.", "아래 두 문제의 생각을 합쳐 새 문제 하나를 내라.", "아래는 꼴을 보여 주는 본보기일 뿐이다. 이것과 다른 새 문제를 내라."][lv]
    past = list(dict.fromkeys(h["why"] for h in reversed(hist) if h["kind"] == "invent" and not h["ok"] and h.get("step") is not None))[:2]
    miss = [m["q"] for m in load(MISSES, []) if not DANGER.search(m["q"])][-2:] if lv == 2 else []
    why, last = "", ""
    for i in range(3):
        if STOP.is_set(): return False
        p = ("너는 파이썬 함수 연습 문제를 내는 사람이다. 주제는 " + topic(tasks) + "\n" + todo + "\n본보기:\n" + "\n".join(map(show, base))
             + "\n지킬 것: desc에는 입력 순서, 계산 방법, 돌려줄 값, 반올림과 빈 값 규칙을 빠짐없이 적는다. 누가 풀어도 답이 하나로 정해져야 한다. inputs는 서로 다른 입력 5묶음이고 답은 적지 않는다.\n"
             + ("이미 있는 이름: " + ", ".join(x["title"] for x in known[-20:]) + "\n") + (f"사용자가 물었던 것: {' / '.join(miss)[:300]}\n" if miss else "")
             + ("전에 이렇게 실패했다: " + " / ".join(past) + "\n" if past and not why else "") + (f"방금 낸 문제: {last[:600]}\n틀린 점: {why}\n고쳐서 다시 내라.\n" if why else "") + "본보기와 같은 꼴의 JSON 하나만 답해라.")
        say(f"[문제 내기 {lv+1}단계 {STEPS[lv]}] ", end=""); rest()
        r = llm({"model": model, "temperature": min(1.0, .6 + .15 * i), "max_tokens": 600, "reasoning_effort": "none", "response_format": FORM, "messages": [{"role": "user", "content": p}]})
        last = unthink(r["choices"][0]["message"].get("content") or ""); d, why = check_problem(last, known)
        if d:
            say(d["title"]); outs, codes, fl, ins = [], [], d["fields"], d["inputs"]
            for j, st in enumerate(STYLES.values()):
                if STOP.is_set(): return False
                c = clean(ask(model, f"파이썬 함수 `f`를 써라. 인자는 {len(fl)}개({', '.join(fl)})를 순서대로 받는다.\n할 일: {d['desc']}\n부르는 꼴: f({', '.join(map(repr, ins[0]))})\n방법: {st}\n표준 모듈({', '.join(sorted(OKMOD))})만 쓰고 파일·인터넷·input은 쓰지 않는다.", .2 + .3 * j), "f")
                o = execute(c, "f", ins); codes.append(c); e = next((x["err"] for x in o if "err" in x), None)
                if e: why = f"풀어 보니 오류가 났다({e[:80]}). 더 쉽고 분명하게 써라"; break
                k = next((k for k in range(len(ins)) if outs and not same(o[k]["ok"], outs[0][k]["ok"])), None)
                if k is not None: why = f"설명이 모호해 푼 사람마다 답이 달랐다. 입력 {ins[k]}에 {outs[0][k]['ok']!r}와 {o[k]['ok']!r}가 나왔다. 규칙을 더 분명히 적어라"; break
                outs.append(o)
            if not why and len({json.dumps(x) for x in outs[0]}) < 2: why = "어떤 입력을 넣어도 답이 같다. 입력에 따라 답이 달라지는 문제를 내라"
            if not why and len({shape(c) for c in codes}) < 2: why = "세 답의 코드가 똑같아 맞는지 견줄 수 없다. 단계가 조금 더 있는 문제를 내라"
        log(kind="invent", ok=not why, step=lv, why=why, **({"title": d["title"]} if d else {}))
        if why: say("  다시: " + why); continue
        pr.append({"id": next_p(pr), "title": d["title"], "desc": d["desc"], "fields": fl, "code": min(codes, key=size), "cases": [[a, x["ok"]] for a, x in zip(ins, outs[0])]}); store(PRACTICE, pr)
        say("  셋이 같은 답. 연습용으로 저장"); now = step(logs())
        if now > lv: say(f"  문제 내기 {now+1}단계({STEPS[now]})로 올라감")
        return True
    return False
@locked
def accept(pid, ok):
    """사람이 맞다고 확인한 연습용 도구만 정식 도구가 된다."""
    pr = load(PRACTICE, []); x = next((x for x in pr if x["id"] == pid), None)
    if not x: return "이미 처리했습니다."
    if ok:
        tasks = load_tasks(); n = "own_" + pid[2:]; h = len(x["cases"]) // 2
        tasks[n] = [x["desc"], x["cases"][:-h], x["cases"][-h:], [x["title"]] + x["fields"]]; code = re.sub(rf"\b{x['fn']}\b" if "fn" in x else r"\bf\b(?=\()", n, x["code"])
        g = grade(code, n, tasks[n])
        if g[0] != g[1]: return "다시 시험하니 통과하지 못해 올리지 않았습니다."
        keep(n, code); save_tasks(tasks)
    store(PRACTICE, [y for y in pr if y["id"] != pid]); return "정식으로 올렸습니다." if ok else "버렸습니다."
@locked
def miss(q):
    m = load(MISSES, []); q = q.strip()[:500]
    if q and all(x["q"] != q for x in m): m.append({"t": time.strftime("%Y-%m-%d"), "q": q}); store(MISSES, m[-100:])
@locked
def forget(q): store(MISSES, [m for m in load(MISSES, []) if m["q"] != q])
def report_card():
    """선생님(Claude)에게 보낼 글. 여기 적힌 것 말고는 아무것도 나가지 않는다."""
    tasks, hist = load_tasks(), logs(); bad = {}
    for h in hist:
        if h["kind"] == "try" and not h["pass"] and h["task"] in tasks and not current(h["task"]): bad[h["task"]] = h.get("notes", [])[:2]
    inv = [h for h in hist if h["kind"] == "invent"]
    return "svr 학습 요청\n" + json.dumps({"못 답한 질문": [m["q"] for m in load(MISSES, [])], "못 푼 할 일": {label(n, tasks[n])[0]: [tasks[n][0], v] for n, v in bad.items()},
        "실력 시험": load(SCORES, [])[-6:], "요령": {"채택": sum(x["on"] for x in load(LESSONS, [])), "전체": len(load(LESSONS, []))}, "문제 내기 단계": f"{step(hist)+1}/3 {STEPS[step(hist)]}", "새 문제": {"성공": sum(h["ok"] for h in inv), "시도": len(inv)}, "도구": [label(n, t)[0] for n, t in tasks.items() if current(n)]}, ensure_ascii=False, indent=1)
@locked
def take_packs():
    """선생님이 만든 묶음(packs 폴더의 json)을 받는다. 코드는 채점에 모두 통과해야 들어온다."""
    PACKS.mkdir(parents=True, exist_ok=True); out = []
    for p in sorted(PACKS.glob("*.json")):
        d = load(p, None); tasks = load_tasks(); a = b = 0
        if not isinstance(d, dict): p.replace(p.with_suffix(".bad")); out.append(f"{p.name}: 읽지 못함"); continue
        for n, x in (d.get("tools") or {}).items():
            try: t = x["task"]; assert re.fullmatch(r"[a-z][a-z0-9_]{1,40}", n) and n not in BASE and len(t) == 4 and len(t[1]) + len(t[2]) >= 4; g = grade(x["code"], n, t); assert g[0] == g[1]
            except Exception: b += 1; continue
            tasks[n] = t; save_tasks(tasks); a += 1
            if current(n) != x["code"]: keep(n, x["code"])
        ls = load(LESSONS, []); have = {x["tip"] for x in ls}
        new = [{"about": str(x["about"])[:300], "tip": str(x["tip"])[:700], "from": "선생님", "on": False, "tested": False} for x in d.get("lessons") or [] if x.get("about") and x.get("tip") and x["tip"] not in have]
        store(LESSONS, ls + new); done = set(d.get("answered") or []); store(MISSES, [m for m in load(MISSES, []) if m["q"] not in done])
        p.replace(p.with_suffix(".done")); out.append(f"{p.name}: 도구 {a}개, 요령 {len(new)}개 받음" + (f", 도구 {b}개는 채점에 떨어져 버림" if b else ""))
    for x in out: say("[선생님 묶음] " + x)
    return out
# ---------- 여러 PC가 배운 것 나누기 ----------
# 공유 폴더(구글 드라이브 같은 동기화 폴더나 USB)에 PC마다 파일 하나를 둔다. 서버는 없다.
# 나가는 것: 사람이 올린 도구와 채택한 요령뿐. 질문·대화·PC 이름·점수는 나가지 않는다.
WAIT, PER = 10, 50  # 확인을 기다리는 '받은 도구'의 최대 개수, 한 PC에서 읽는 최대 개수
def key(*a): return hashlib.sha256(json.dumps(a, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
def tool_key(desc, cases): return key(desc, sorted(json.dumps(c, ensure_ascii=False, sort_keys=True) for c in cases))
@locked
def next_p(pr):
    c = load(CONF, {}); c["last_p"] = max([int(x["id"][2:]) for x in pr] + [c.get("last_p", 0)]) + 1; store(CONF, c); return f"p_{c['last_p']}"
@locked
def pc_id():
    """컴퓨터 이름 대신 쓰는 아무 뜻 없는 번호."""
    c = load(CONF, {})
    if not c.get("pc"): c["pc"] = os.urandom(6).hex(); store(CONF, c)
    return c["pc"]
def shareable(tasks):
    """나눌 수 있는 것 전부. 화면에 그대로 보여 주고 하나씩 뺄 수 있다."""
    out = []
    for n, t in tasks.items():
        code = current(n)
        if n in SEED or is_web(t) or not code: continue
        cases = t[1] + t[2]; k = tool_key(t[0], cases); l = label(n, t)
        out.append({"k": k, "kind": "도구", "title": l[0], "data": {"title": l[0], "desc": t[0], "fields": l[1:], "cases": cases, "fn": "u_" + k, "code": re.sub(rf"\b{n}\b", "u_" + k, code)}})
    for x in load(LESSONS, []):
        if x["on"]: out.append({"k": key(x["tip"]), "kind": "요령", "title": x["about"], "data": {"about": x["about"], "tip": x["tip"]}})
    return out
def guess_share():
    """구글 드라이브 앱이 만든 드라이브에서 'svr-공유' 폴더를 찾아 미리 적어 준다. 켜는 것은 사람이 누른다."""
    if os.name != "nt": return ""
    for root in [Path.home()] + [Path(f"{c}:/") for c in "DEFGHIJKLMNOPQRSTUVWXYZ"]:
        try:
            if not root.is_dir(): continue
            for p in [root / "내 드라이브" / "svr-공유", root / "My Drive" / "svr-공유", *(root / ".shortcut-targets-by-id").glob("*/svr-공유")]:
                if p.is_dir(): return str(p)
        except OSError: pass
    return ""
def share_file(d): return Path(d) / f"svr-{pc_id()}.json"
def give(d):
    hide = set(load(CONF, {}).get("hide", [])); items = [x for x in shareable(load_tasks()) if x["k"] not in hide]
    pack = {"svr": 1, "pc": pc_id(), "tools": [x["data"] for x in items if x["kind"] == "도구"], "lessons": [x["data"] for x in items if x["kind"] == "요령"]}
    if load(share_file(d), None) != pack: store(share_file(d), pack)
    return len(items)
def good_tool(x):
    """남이 보낸 도구의 꼴 검사. 어긋나면 AssertionError 등이 난다."""
    cs = x["cases"]; assert all(isinstance(x[k], str) for k in ("title", "desc", "fn", "code")) and isinstance(x["fields"], list) and isinstance(cs, list)
    assert 0 < len(x["title"]) <= 60 and 0 < len(x["desc"]) <= 1000 and len(x["code"]) <= 8000 and 4 <= len(cs) <= 50 and len(json.dumps(cs)) <= 50000
    assert all(isinstance(c, list) and len(c) == 2 and isinstance(c[0], list) for c in cs) and len({len(c[0]) for c in cs}) == 1 and cs[0][0] and len(x["fields"]) <= len(cs[0][0])
    k = tool_key(x["desc"], cs); assert x["fn"] == "u_" + k; return k
def receive(d):
    """다른 PC의 파일을 읽는다. 도구는 여기서 다시 채점해 '확인 대기'로, 요령은 이 PC의 실력 시험을 거쳐야 켜진다."""
    me, tasks, seen = pc_id(), load_tasks(), set(load(CONF, {}).get("seen", [])); pcs, a, b, bad, left = set(), 0, 0, 0, 0
    pr, ls = load(PRACTICE, []), load(LESSONS, [])
    have = {tool_key(t[0], t[1] + t[2]) for t in tasks.values()} | {tool_key(x["desc"], x["cases"]) for x in pr}; tips_ = {x["tip"] for x in ls}
    for p in sorted(Path(d).glob("svr-*.json")):
        try: x = load(p, None) if p.stat().st_size <= 2_000_000 else None
        except OSError: x = None
        if not isinstance(x, dict) or x.get("svr") != 1 or not isinstance(x.get("pc"), str): bad += 1; continue
        if x["pc"] == me: continue
        pcs.add(x["pc"])
        for t in (x["tools"] if isinstance(x.get("tools"), list) else [])[:PER]:
            try: k = good_tool(t)
            except Exception: bad += 1; continue
            if k in have or k in seen: continue
            if sum("from" in y for y in pr) >= WAIT: left += 1; continue
            seen.add(k)
            try: ok = not DANGER.search(t["title"] + t["desc"]); g = grade(t["code"], t["fn"], [t["desc"], t["cases"], []]) if ok else (0, 1)
            except Exception: g = (0, 1)
            if g[0] != g[1]: bad += 1; continue
            pr.append({"id": next_p(pr), "title": t["title"], "desc": t["desc"], "fields": [str(f)[:30] for f in t["fields"]], "fn": t["fn"], "code": t["code"], "cases": t["cases"], "from": "다른 PC"}); a += 1
        for t in (x["lessons"] if isinstance(x.get("lessons"), list) else [])[:PER]:
            if not isinstance(t, dict) or not all(isinstance(t.get(k), str) and 0 < len(t[k]) <= n for k, n in (("about", 1000), ("tip", 2000))): bad += 1; continue
            k = key(t["tip"])
            if k in seen or t["tip"] in tips_: continue
            seen.add(k); tips_.add(t["tip"]); ls.append({"about": t["about"], "tip": t["tip"], "from": "다른 PC", "on": False, "tested": False}); b += 1
    store(PRACTICE, pr); store(LESSONS, ls); setconf(seen=sorted(seen))
    return f"다른 PC {len(pcs)}대에서 도구 {a}개(확인 대기), 요령 {b}개(시험 대기) 받음" + (f", {left}개는 다음에 받음" if left else "") + (f", {bad}개는 검사에 떨어져 버림" if bad else "")
@locked
def sync(quiet=False):
    """공유 폴더를 정했을 때만 주고받는다. 폴더가 없으면(인터넷·USB 끊김) 학습은 그대로 이어 간다."""
    d = load(CONF, {}).get("share")
    if not d: return "공유 폴더를 정하지 않아 나누지 않습니다."
    if not Path(d).is_dir(): m = f"공유 폴더를 찾지 못해 이번에는 나누지 않습니다: {d}"
    else:
        try: r = receive(d); m = f"{r}. 내 것 {give(d)}개 올려 둠."; JOB["synced"] = time.strftime("%H:%M")
        except OSError as e: m = f"공유 폴더를 읽거나 쓰지 못했습니다: {e.strerror or type(e).__name__}"
    if not quiet or m != JOB.get("sync_msg"): say("[나누기] " + m)
    JOB["sync_msg"] = m; return m
@locked
def set_share(d):
    """폴더를 바꾸거나 끈다. 끄거나 옮기면 전 폴더에서 내 파일을 지운다."""
    d = d.strip().strip('"'); c = load(CONF, {}); old = c.get("share")
    if d and not (Path(d).is_absolute() and Path(d).is_dir()): return "그런 폴더가 없습니다. 탐색기 주소창의 경로를 그대로 붙여 넣어 주세요."
    if old and old != d:
        try: share_file(old).unlink(missing_ok=True)
        except OSError: pass
    setconf(share=d); return sync() if d else "나누기를 껐습니다. 공유 폴더에서 이 PC의 파일을 지웠습니다."
# ---------- 새 판(패치) 받기 ----------
# 공유 폴더나 인터넷에서 patch-svr.json을 받는다. 서명이 맞고 자체 시험을 통과해야 바꾼다.
ME = Path(__file__).resolve(); PREV = ME.with_name("svr.py.prev"); PATCH = "patch-svr.json"
def signed(version, code, note, sig):
    """RSA 3072, PKCS#1 v1.5, SHA-256."""
    msg = f"svr-patch\n{version}\n{hashlib.sha256(code).hexdigest()}\n{note}".encode(); size = (PUB.bit_length() + 7) // 8
    tail = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(msg).digest()
    return len(sig) == size and pow(int.from_bytes(sig, "big"), 65537, PUB) == int.from_bytes(b"\0\1" + b"\xff" * (size - 3 - len(tail)) + b"\0" + tail, "big")
def fetch():
    """받을 수 있는 패치 글들. 인터넷은 여섯 시간에 한 번, 끊겨 있었으면 다음 차례에 다시 본다."""
    out, d, url = [], load(CONF, {}).get("share"), PATCH_URL
    try:
        p = Path(d) / PATCH if d else None
        if p and p.is_file() and p.stat().st_size < 2_000_000: out.append(p.read_text(encoding="utf-8"))
    except (OSError, ValueError): pass
    if url.startswith("https://") and time.time() - JOB.get("net_ok", 0) > 6 * 3600:
        try:
            with urllib.request.urlopen(url, timeout=8) as r: out.append(r.read(2_000_000).decode()); JOB["net_ok"] = time.time()
        except (OSError, ValueError): pass
    return out
@locked
def patch():
    """새 판이 있으면 바꿔 넣고 True. 쓰던 판은 svr.py.prev로 남긴다."""
    skip = load(CONF, {}).get("skip", 0); best = None
    for raw in fetch():
        try:
            x = json.loads(raw); v, note, code, sig = x["version"], x["note"], base64.b64decode(x["code"], validate=True), bytes.fromhex(x["sig"])
            assert type(v) is int and isinstance(note, str) and signed(v, code, note, sig)
        except Exception: say("[새 판] 서명이 맞지 않는 파일이라 무시했습니다."); continue
        if v > max(VERSION, skip, JOB.get("got", 0)) and (not best or v > best[0]): best = (v, note, code)
    if not best: return False
    v, note, code = best; new = ME.with_name("svr_new.py")
    try:
        new.write_bytes(code); p = subprocess.run([sys.executable, str(new), "selftest"], capture_output=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if p.returncode or p.stdout.decode("utf-8", "replace").strip() != f"svr-ok {v}": setconf(skip=v); say(f"[새 판] {v}판이 자체 시험에 떨어져 쓰지 않습니다."); return False
        shutil.copyfile(ME, PREV); patient(lambda: new.replace(ME))
    except (OSError, subprocess.TimeoutExpired) as e: say(f"[새 판] 바꾸지 못했습니다: {type(e).__name__}"); return False
    finally: new.unlink(missing_ok=True)
    JOB["got"] = v; say(f"[새 판] {v}판을 받았습니다. {note}".strip() + " 다음에 켤 때부터 씁니다."); log(kind="patch", version=v); return True
@locked
def rollback():
    """이전 판으로 되돌리고, 되돌린 판은 다시 받지 않는다."""
    if not PREV.exists(): return "되돌릴 이전 판이 없습니다."
    m = re.search(r"^VERSION = (\d+)", ME.read_text(encoding="utf-8"), re.M); setconf(skip=int(m[1]) if m else VERSION)
    patient(lambda: PREV.replace(ME)); JOB.pop("got", None); return "이전 판으로 되돌렸습니다. svr을 껐다 켜면 바뀝니다."
def selftest():
    assert WEB and CHECK.strip()
    for n in BASE:
        g = grade(BASE[n], n, SEED[n])
        if g[0] != g[1]: raise Halt(n)
    print(f"svr-ok {VERSION}")
def syncer(every=600):
    """svr이 켜져 있는 동안 10분마다 주고받고 새 판을 본다. 코딩 중에는 run()이 알아서 나눈다."""
    while True:
        threading.Event().wait(every)
        if running(): continue
        try:
            if load(CONF, {}).get("share"): sync(quiet=True)
            patch()
        except Exception as e: say(f"[나누기] 이번에는 건너뜁니다: {type(e).__name__}")
def restart():
    """새 판을 켠다. 켜자마자 죽으면 이전 판으로 되돌리고 False."""
    t = time.time()
    try: r = subprocess.call([sys.executable, str(ME), *sys.argv[1:]])
    except KeyboardInterrupt: return True
    if r and time.time() - t < 20: rollback(); say("[새 판] 새 판이 켜지지 않아 이전 판으로 되돌렸습니다."); return False
    return True
def practise(model, end):
    """할 일이 다 끝나면 하는 연습: 요령 시험, 그다음 새 문제."""
    if not any(s["model"] == model and s.get("total") == len(EXAM) for s in load(SCORES, [])): score(model, "처음 실력")
    try_lessons(model)
    if not model_problem(load_tasks(), load(PRACTICE, [])): return say('본보기로 삼을 문제가 아직 없어 새 문제는 내지 않습니다.')
    while time.time() < end and not STOP.is_set() and len(load(PRACTICE, [])) < 30: invent(model, load_tasks())
    if len(load(PRACTICE, [])) >= 30: say("확인을 기다리는 연습 문제가 30개라 새로 만들지 않습니다.")
def idle_seconds():
    """키보드·마우스를 안 쓴 시간(초). 알 수 없으면 None이고, 그때는 자동 연습을 하지 않는다."""
    if os.name != "nt": return None
    try:
        import ctypes
        class L(ctypes.Structure): _fields_ = [("size", ctypes.c_uint), ("t", ctypes.c_uint)]
        x = L(ctypes.sizeof(L), 0)
        return ((ctypes.windll.kernel32.GetTickCount() - x.t) & 0xFFFFFFFF) / 1000 if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(x)) else None
    except Exception: return None
IDLE, BACK, DAILY = 600, 30, 60  # 10분 안 쓰면 시작, 30초 안에 쓰면 멈춤, 하루 최대 60분
def daily(c=None):
    """하루에 자동 연습할 분. 설정 daily로 바꾸고, 0이면 제한이 없다. 이상한 값이면 60분."""
    d = (load(CONF, {}) if c is None else c).get("daily", DAILY)
    return d if type(d) in (int, float) and 0 <= d <= 1440 else DAILY
def shell(*a):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *a], capture_output=True, timeout=60, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)); return r.returncode, r.stdout.decode("utf-8", "replace").strip()
# 안전 검사 파일. svr 폴더에 check.ps1이 없으면 이것을 써 넣는다(있으면 건드리지 않는다)
CHECK = r'''# 읽기만 하는 안전 검사. 종료 코드 0 = 이상 없음, 1 = 멈춤.
# 읽지 못한 항목은 "모름"이며, 모르면 안전하다고 보지 않고 멈춤으로 친다.
param([string]$Save, [string]$Compare, [double]$MinFreeGB = 0, [double]$MinDiskGB = 5)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
# 빈 메모리 기준: 12GB가 안 되는 PC는 시작할 때 1.5GB, 하는 동안 0.4GB(모델이 올라가 있음). 그 밖은 2GB
if (-not $MinFreeGB) { $MinFreeGB = if ((Get-CimInstance Win32_OperatingSystem -ErrorAction Ignore).TotalVisibleMemorySize -lt 12MB) { if ($Compare) { 0.4 } else { 1.5 } } else { 2 } }
$stop = New-Object System.Collections.ArrayList
function Add-Stop($m) { [void]$stop.Add($m) }
$now = Get-Date; $before = $null
if ($Compare) {
  try { $before = Get-Content $Compare -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json; $since = [datetime]::Parse($before.time, $null, 'RoundtripKind') }
  catch { Add-Stop "이전 상태 파일을 읽지 못함: $Compare" }
}
if (-not $since) { $since = $now.AddMinutes(-10) }

# 1. 로그인
$bad = $null
try {
  $u = [ADSI]"WinNT://$env:COMPUTERNAME/$env:USERNAME,user"; $bad = [int]$u.BadPasswordAttempts.Value
  if ($u.IsAccountLocked) { Add-Stop '계정이 잠겨 있음' }
  if ($before -and $bad -gt [int]$before.bad) { Add-Stop "로그인 실패가 늘어남: $($before.bad)번 -> ${bad}번" }
  elseif (-not $before -and $bad -ge 3) { Add-Stop "로그인 실패가 이미 ${bad}번 쌓여 있음" }
} catch { Add-Stop '모름: 로그인 상태를 읽지 못함' }

# 2. 그래픽 드라이버, 하드웨어, 블루스크린, 갑작스러운 재부팅
try {
  $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction Stop | Where-Object {
      ($_.ProviderName -match '^(nvlddmkm|Display)$') -or ($_.ProviderName -match 'WHEA' -and $_.Level -in 1, 2, 3) -or
      ($_.ProviderName -match 'WER-SystemErrorReporting' -and $_.Id -eq 1001) -or ($_.ProviderName -match 'Kernel-Power' -and $_.Id -eq 41) })
  if ($ev.Count) { Add-Stop "그래픽·하드웨어·비정상 종료 기록 $($ev.Count)개 (가장 최근: $($ev[0].TimeCreated) $($ev[0].ProviderName) $($ev[0].Id))" }
} catch { if ($_.FullyQualifiedErrorId -notmatch 'NoMatchingEventsFound') { Add-Stop '모름: 시스템 기록을 읽지 못함' } }

# 3. 메모리와 디스크
$free = $null; $disk = $null
try {
  $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop; $free = [math]::Round($os.FreePhysicalMemory / 1MB, 1); $disk = [math]::Round((Get-PSDrive C -ErrorAction Stop).Free / 1GB, 1)
  if ($free -lt $MinFreeGB) { Add-Stop "빈 메모리 부족: ${free}GB" }
  if ($disk -lt $MinDiskGB) { Add-Stop "C 드라이브 여유 부족: ${disk}GB" }
  if ($before -and $os.LastBootUpTime -gt $since) { Add-Stop "작업 도중에 다시 켜짐: $($os.LastBootUpTime)" }
} catch { Add-Stop '모름: 메모리나 디스크를 읽지 못함' }

# 4. 로컬 AI가 그래픽카드를 쓰는지
if (Get-Process ollama -ErrorAction Ignore) {
  $l = Select-String -Path "$env:LOCALAPPDATA\Ollama\server.log" -Pattern 'inference compute' -ErrorAction Ignore | Select-Object -Last 1
  if ($l) { if ($l.Line -notmatch 'library=cpu') { Add-Stop 'Ollama가 그래픽카드를 쓰도록 잡혀 있음' } }
  else {  # 기록에 없으면 올라가 있는 모델이 그래픽카드 메모리를 쓰는지 직접 묻는다
    try {
      $m = @((Invoke-RestMethod 'http://127.0.0.1:11434/api/ps' -TimeoutSec 20).models | Where-Object { $_ })
      if (@($m | Where-Object { $_.size_vram -gt 0 }).Count) { Add-Stop 'Ollama가 그래픽카드를 쓰고 있음' }
      elseif (-not $m.Count -and '0' -notin $env:OLLAMA_VULKAN, [Environment]::GetEnvironmentVariable('OLLAMA_VULKAN', 'User'), [Environment]::GetEnvironmentVariable('OLLAMA_VULKAN', 'Machine')) { Add-Stop '모름: Ollama가 CPU로 도는지 확인하지 못함' }
    } catch { Add-Stop '모름: Ollama가 CPU로 도는지 확인하지 못함' }
  }
}

# 5. 임시 폴더 프로필로 떠 있는 크롬·엣지
$tmp = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe' OR Name='msedge.exe'" -ErrorAction Ignore | Where-Object { $_.CommandLine -match '--user-data-dir="?[^"]*\\Temp\\' -and $_.CommandLine -notmatch '--type=' } | Where-Object {
    # Edge 자체 도우미가 스스로 띄우는 것은 Windows의 정상 동작이라 뺀다
    $pp = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.ParentProcessId)" -ErrorAction Ignore
    -not ($pp -and $pp.ExecutablePath -like "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\*platform_experiences_helper.exe" -and $pp.CreationDate -le $_.CreationDate) })
if ($tmp.Count) { Add-Stop "임시 프로필로 띄운 브라우저가 $($tmp.Count)개 떠 있음" }

"상태: 로그인 실패 ${bad}번, 빈 메모리 ${free}GB, C 여유 ${disk}GB, 기록 확인 시작 $($since.ToString('HH:mm:ss'))"
if ($stop.Count) { '멈춤'; $stop | ForEach-Object { "- $_" }; exit 1 }
if ($Save) {
  try { [IO.File]::WriteAllText($Save, (@{ time = $now.ToString('o'); bad = $bad } | ConvertTo-Json), (New-Object Text.UTF8Encoding $false)) } catch { '멈춤'; "- 상태를 저장하지 못함: $Save"; exit 1 }
}
'이상 없음'; exit 0
'''
def safety(first=False):
    """안전하면 빈 글, 아니면 까닭. 검사하지 못해도 안전하다고 보지 않는다."""
    f = HOME / "check.ps1"
    try:
        if not f.exists(): f.write_text(CHECK, encoding="utf-8-sig")
        code, out = shell("-File", str(f), "-Save" if first else "-Compare", str(HOME / "check_base.json"))
    except (OSError, subprocess.SubprocessError) as e: return f"안전 검사를 하지 못함: {type(e).__name__}"
    return "" if code == 0 else " / ".join(x[2:] for x in out.splitlines() if x.startswith("- ")) or "안전 검사 실패"
def unload(base=None):
    """자동 연습을 시작하기 전에 Ollama에 올라 있는 두뇌를 내리고, 내린 수를 돌려준다.
    올라 있는 채로 빈 메모리를 재면 메모리가 작은 PC는 늘 모자라게 나와서 한 판이 끝날 때마다 쉬게 된다."""
    if base is None:
        if ENG or engine_on():  # 내장 엔진은 꺼서 비우고, 연습을 시작할 때 다시 켠다
            n = engine_down()
            if n: time.sleep(3)
            return n
        if not URL.endswith(":11434/v1"): return 0
        base = URL[:-3]
    op = urllib.request.build_opener(urllib.request.ProxyHandler({})); n = 0
    try:
        with op.open(base + "/api/ps", timeout=10) as f: ms = json.load(f).get("models") or []
        for m in ms:
            with op.open(urllib.request.Request(base + "/api/generate", json.dumps({"model": m["name"], "keep_alive": 0}).encode(), {"Content-Type": "application/json"}), timeout=30): n += 1
        if n: time.sleep(3)
    except Exception: pass
    return n
def guardian(stop):
    """자동 연습 동안 30초마다 검사한다. 이상하면 멈추고 자동 연습도 끈다."""
    while not stop.wait(30):
        why = safety()
        if stop.is_set(): return
        if why: STOP.set(); setconf(auto=False); say(f"안전 검사에서 이상이 보여 멈추고 자동 연습을 껐습니다: {why}"); log(kind="safety", why=why); return
def crashed():
    """마지막 비정상 종료가 블루스크린이면 True, 정전이나 강제 종료면 False, 모르면 None."""
    try: code, out = shell("-Command", "$e = Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Kernel-Power';Id=41} -MaxEvents 1 -ErrorAction Stop; $b = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime; if ([math]::Abs(($e.TimeCreated - $b).TotalMinutes) -gt 10) { 'none' } else { ([xml]$e.ToXml()).Event.EventData.Data | Where-Object { $_.Name -eq 'BugcheckCode' } | ForEach-Object { $_.'#text' } }")
    except (OSError, subprocess.SubprocessError): return None
    return False if out in ("0", "none") else True if out.isdigit() else None
def ready():
    """풀 웹 문제만 남았는데 스브르 화면이 닫혀 있으면 시작하지 않는다."""
    t = load_tasks(); left = [n for n in t if not current(n)]; return DESK.open() or not left or any(not is_web(t[n]) for n in left) or bool(model_problem(t, []))
def watcher():
    auto, start = False, 0; c = load(CONF, {})
    if c.get("busy"):  # 정전이면 이어서 하고, 블루스크린이거나 까닭을 모르거나 하루에 두 번 끊기면 끈다
        day = time.strftime("%Y-%m-%d"); bad = crashed(); again = c.get("cut") == day; c.update(auto=c.get("auto", False) and bad is False and not again)
        setconf(busy=False, cut=day, auto=c["auto"]); say("지난번 자동 연습 도중에 꺼졌습니다. " + ("정전이나 강제 종료로 보여 자동 연습은 그대로 둡니다." if c.get("auto") else "안전을 위해 자동 연습을 껐습니다."))
    halt, tried = threading.Event(), 0
    while True:
        time.sleep(5); i = idle_seconds(); c = load(CONF, {}); day = time.strftime("%Y-%m-%d"); used = c.get("used", 0) if c.get("day") == day else 0
        if auto and not running(): auto = False; halt.set(); JOB["gentle"] = False; setconf(busy=False, day=day, used=used + (time.time() - start) / 60); continue
        if auto and (i is None or i < BACK or not c.get("auto", False)) and not STOP.is_set(): STOP.set(); say("컴퓨터를 쓰셔서 연습을 멈춥니다."); continue
        if not auto and i is not None and i >= IDLE and c.get("auto", False) and (not daily(c) or used < daily(c)) and not running() and time.time() - tried > 300 and ready():
            tried = time.time(); unload(); why = safety(True)
            if why: say(f"안전 검사에서 이상이 보여 자동 연습을 시작하지 않습니다: {why}"); continue
            setconf(busy=True); JOB["gentle"] = True
            halt = threading.Event(); threading.Thread(target=guardian, args=(halt,), daemon=True).start(); auto, start = True, time.time(); JOB["t"] = threading.Thread(target=work, daemon=True); JOB["t"].start()
def run(minutes=20):
    STOP.clear(); take_packs(); share_in(); sync(); tasks, model = load_tasks(), brain(); end = time.time() + minutes * 60
    say(f"AI: {model} / 최대 {minutes:g}분 / 멈추려면 Ctrl+C\n")
    try:
        while time.time() < end and not STOP.is_set():  # 못 푼 문제는 시간이 남는 동안 다시 푼다
            hist = logs(); fails = {n: sum(h["kind"] == "try" and h["task"] == n and not h["pass"] for h in hist) for n in tasks}
            todo = sorted((n for n in tasks if not current(n)), key=fails.get)
            webs = [n for n in tasks if is_web(tasks[n]) and not current(n)]; locked = (webs[3:] + [n for n in webs[1:] if n.startswith("web_b")]) if DESK.open() else webs; todo = [n for n in todo if n not in locked]
            if webs and not DESK.open(): say(NOPAGE)
            if not todo: break
            wm = load(CONF, {}).get("web_model"); wm = wm if wm and wm in (models() or []) else model
            for name in todo:
                if time.time() > end or STOP.is_set(): break
                say(f"[만들기] {label(name, tasks[name])[0]}"); solve(wm if is_web(tasks[name]) else model, name, tasks, end)
            if time.time() < end and not STOP.is_set(): try_lessons(model)
            if time.time() < end and not STOP.is_set() and sum(current(n) is not None for n in tasks) >= READY and len(load(PRACTICE, [])) < 30: invent(model, tasks)
        hist = logs(); polished = [h["task"] for h in hist if h["kind"] == "polish"]
        for name in sorted((n for n in tasks if current(n) and not is_web(tasks[n]) and current(n) != BASE.get(n)), key=polished.count):
            if time.time() > end or STOP.is_set() or polished.count(name) >= 2: break
            say(f"[다듬기] {label(name, tasks[name])[0]}"); polish(model, name, tasks)
        if time.time() < end and not STOP.is_set(): practise(model, end)
    except KeyboardInterrupt: say("\n멈췄습니다. 통과한 것은 모두 저장되어 있습니다.")
    share_out()
    if load(CONF, {}).get("share"): sync()
    say(); report()

def report():
    tasks, hist = load_tasks(), logs(); tr = [h for h in hist if h["kind"] == "try"]; done = [n for n in tasks if current(n)]
    print(f"할 일 {len(tasks)}개 가운데 {len(done)}개 완성")
    for n in tasks: print(f"  {'O' if n in done else 'X'} {label(n, tasks[n])[0]}" + (f" ({len(versions(n))}판)" if n in done else ""))
    first = [h["pass"] for h in tr if h["n"] == 1]; pc = lambda r: f"{100*sum(r)//len(r)}%"
    if len(first) >= 20: print(f"첫 시도 성공률: 처음 10번 {pc(first[:10])} → 최근 10번 {pc(first[-10:])}")
    elif first: print(f"첫 시도 성공률: {pc(first)} ({len(first)}번. 20번이 넘으면 처음과 최근을 비교해 보여 줍니다)")
    a = collected(); print(f"훈련 자료: 답 {len(a)}개 모음, 그중 훈련에 쓸 수 있는 통과한 답 {len(training_rows())}개")
    for s in STYLES:
        r = [h["pass"] for h in tr if h["style"] == s]
        if r: print(f"  방식 '{s}': {pc(r)} ({len(r)}번)")

def lit(s): return json.loads(json.dumps(ast.literal_eval(s)))
def label(n, t): return (t[3] if len(t) > 3 else LABEL.get(n)) or [n]
def add_task(title, desc, lines):
    """새 할 일을 저장한다. 뒤쪽 절반의 예는 AI에게 숨긴다. (됐는지, 안내)"""
    tasks, cases, title, desc = load_tasks(), [], title.strip(), desc.strip()
    for i, x in enumerate((x for x in lines.splitlines() if x.strip()), 1):
        try: a, w = x.rsplit("=>", 1); cases.append([lit(f"[{a}]"), lit(w.strip())])
        except Exception: return False, f"예시 {i}번째 줄을 읽지 못했습니다. '입력 => 답' 꼴인지, 글자에 따옴표가 있는지 봐 주세요."
    if not title or not desc or len(cases) < 4: return False, "이름, 설명, 예시 4개가 있어야 채점할 수 있습니다."
    if len({len(c[0]) for c in cases}) > 1 or not cases[0][0]: return False, "예시마다 입력 개수가 같아야 합니다."
    k = 1
    while f"my_tool_{k}" in tasks: k += 1
    h = len(cases) // 2; tasks[f"my_tool_{k}"] = [desc, cases[:-h], cases[-h:], [title]]; save_tasks(tasks)
    return True, f"추가했습니다. 뒤쪽 예시 {h}개는 AI에게 숨기고 채점에만 씁니다."
def add():
    t, d, x = input("이름: "), input("무엇을 하는 함수인가요: "), []
    print("예시를 4개 이상 적고, 끝나면 그냥 엔터.  꼴) 3, 5 => 8   또는  '가나' => 2")
    while l := input(f"{len(x)+1}: ").strip(): x.append(l)
    print(add_task(t, d, "\n".join(x))[1])
def choose(names):
    for i, n in enumerate(names, 1): print(f" {i}. {label(n, load_tasks()[n])[0]}")
    s = input("번호: ").strip(); return names[int(s) - 1] if s.isdigit() and 0 < int(s) <= len(names) else None
def use():
    tasks = load_tasks(); n = choose([n for n in tasks if current(n) and not is_web(tasks[n])])
    if not n: return print("고른 도구가 없습니다.")
    a, w = tasks[n][1][0]; print(tasks[n][0] + f"\n예) {', '.join(map(repr, a))}  → {w!r}")
    try: r = execute(current(n), n, [lit(f"[{input('입력: ')}]")])[0]
    except Exception: return print("입력을 읽지 못했습니다. 예처럼 적어 주세요.")
    print("결과:", r.get("ok", r.get("err")))
def undo_one(n):
    v = versions(n)
    if len(v) < 2: return "되돌릴 이전 판이 없습니다."
    v[-1].replace(v[-1].with_suffix(".old")); log(kind="undo", task=n); return "이전 판으로 되돌렸습니다."
def undo():
    n = choose([n for n in load_tasks() if len(versions(n)) > 1]); print(undo_one(n) if n else "되돌릴 도구가 없습니다.")

# ---------- 대화 ----------
# 대화 도구: 읽고 셈하기만 한다. 파일을 고치거나 프로그램을 돌리거나 인터넷에 나가지 않는다.
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
FNS, DAYS = {"round": round, "abs": abs, "min": min, "max": max, "sqrt": math.sqrt}, "월화수목금토일"
TOOLSET = {"tool_rounds": 3, "doc_parts": 3, "doc_chars": 600, "wiki_chars": 800, "notes": 50, "note_chars": 200, "chat_parts": 3, "chat_chars": 300, "more_parts": 2, "self_chars": 80}  # (끝의 둘: 더 받아 둔 자료 파일에서 가져오는 토막 수, 자기 자신을 묻는 말에 svr가 직접 답하는 물음 길이) 한 답에 도구를 부르는 횟수(같은 것을 또 부르면 세지 않고 앞의 결과를 준다), 자료에서 가져오는 토막 수, 토막 길이(글자), 위키백과 토막 길이(글자). 설정 파일의 같은 이름 칸이 있으면 그 값을 쓴다
def knob(k, c=None): v = (load(CONF, {}) if c is None else c).get(k); return v if type(v) is int and v > 0 else TOOLSET[k]
def calc(expression):
    """식을 파이썬으로 돌리지 않고, 숫자와 사칙연산·괄호·몇 가지 함수만 직접 읽어 셈한다."""
    s = re.sub(r"(?<=[\d)\s])[xX×](?=[\s\d(])", "*", str(expression)).replace("×", "*").replace("÷", "/").replace("^", "**").replace("−", "-")
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s); s = re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*[\d(])", r"(\1/100)", s); s = re.sub(r"[원개명\s=?]", "", s)
    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 300 or abs(a) > 1e6): raise ValueError
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FNS and not n.keywords: return FNS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError
    try:
        v = ev(ast.parse(s, mode="eval").body)
        if isinstance(v, float): v = round(v, 10); v = int(v) if v == int(v) else v
        return f"{v:,}"
    except ZeroDivisionError: return "0으로 나눌 수 없음"
    except Exception: return f"식을 읽지 못함. 숫자와 + - * / ( ) 만 써서 다시 적을 것: {expression}"
def aday(s):
    s = str(s).strip(); near = {"오늘": 0, "today": 0, "": 0, "내일": 1, "tomorrow": 1, "모레": 2, "글피": 3, "어제": -1, "yesterday": -1, "그저께": -2, "그제": -2}
    if s.lower() in near: return datetime.date.today() + datetime.timedelta(days=near[s.lower()])
    m = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", s)
    if m: return datetime.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일?|^(\d{1,2})[-/.](\d{1,2})$", s)  # 해가 없으면 오늘이나 그 뒤에 처음 오는 그 날짜
    if not m: raise ValueError(f"날짜를 읽지 못함. 2027-01-08 꼴로 적을 것: {s}")
    t = datetime.date.today(); d = datetime.date(t.year, int(m[1] or m[3]), int(m[2] or m[4])); return d if d >= t else d.replace(year=t.year + 1)
def dated(d): return f"{d.isoformat()} {DAYS[d.weekday()]}요일"
def date_info(date="오늘"): return dated(aday(date))
def date_add(date="오늘", days=0): return dated(aday(date) + datetime.timedelta(days=int(days or 0)))
def days_between(start="오늘", end="오늘"): a, b = aday(start), aday(end); return f"{dated(a)}부터 {dated(b)}까지 {(b - a).days}일"
def docs(c=None):
    """자료 폴더. 설정의 docs가 없으면 svr 폴더의 '자료'."""
    p = (load(CONF, {}) if c is None else c).get("docs"); return Path(p) if isinstance(p, str) and p else HOME / "자료"
def doc_files(root):
    try: root = root.resolve(); return [f for f in sorted(root.rglob("*")) if f.suffix.lower() in (".txt", ".md") and f.is_file() and root in f.resolve().parents]
    except OSError: return []
def bits(s):
    """찾을 낱말 조각: 한글 낱말은 두 글자씩, 영문·숫자 낱말은 통째로."""
    out = set()
    for w in re.findall(r"[0-9a-z]+|[가-힣]+", str(s).lower()): out |= {w} if w[0] < "가" else {w[i:i + 2] for i in range(len(w) - 1)} or {w}
    return out
def pieces(f, size):
    """글을 빈 줄에서 끊어 size자 안팎의 토막으로 내준다. 큰 파일도 통째로 메모리에 올리지 않는다."""
    with f.open("rb") as b:
        try: codecs.getincrementaldecoder("utf-8")().decode(b.read(65536)); enc = "utf-8-sig"
        except UnicodeDecodeError: enc = "cp949"
    buf = ""
    with f.open(encoding=enc, errors="replace") as r:
        for line in r:
            line = line.strip()
            if line: buf += ("\n" if buf else "") + line
            while len(buf) > size: yield buf[:size]; buf = buf[size:]
            if not line and len(buf) >= size // 3: yield buf; buf = ""
    if buf: yield buf
def search_docs(query, c=None):
    """자료 폴더의 글(.txt, .md)에서 물음과 낱말이 가장 많이 겹치는 토막을 찾아 준다. 받아 둔 위키백과와 더 받아 둔 자료 파일에서도 찾고, 영어로 된 글은 물음을 영어 낱말로 바꿔 찾는다."""
    c = load(CONF, {}) if c is None else c; q, top, size, best = bits(query), knob("doc_parts", c), knob("doc_chars", c), []
    wk = wiki_file(c) if q else None; more = more_files(c) if q else []; fs = [] if c.get("_out") else doc_files(docs(c))  # 바깥 문으로 온 물음에는 자료 폴더의 글을 내주지 않는다(위키백과와 더 받아 둔 자료 파일만)
    en = en_terms(query, c, wk, any(o[2] == "en" for o in more)) if q and (fs or more) else []; q = q | bits(" ".join(en))  # 영어로 된 글도 걸리게 물음의 낱말을 영어로 바꿔 더한다
    for f in fs:
        try:
            for p in pieces(f, size):
                x = (f.stem + " " + p).lower(); flat = re.sub(r"\s+", "", x); words = set(re.findall(r"[0-9a-z]+", x)); n = sum((g in words) if g[0] < "가" else (g in flat) for g in q)
                if n and (len(best) < top or n > best[-1][0]): best.append((n, f.name, p)); best.sort(key=lambda o: -o[0]); del best[top:]
        except OSError: continue
    res = None
    if wk:  # 받아 둔 위키백과가 있으면: 자료 폴더에서 물음의 낱말(끝말을 뗀 것)과 가장 많이 겹치는 토막 하나와, 낱말 조각이 둘 넘게(3분의 1 넘게) 겹치는 토막을 먼저 두고, 남는 자리(적어도 하나)를 위키백과로 채운다. 자료 폴더에서 찾은 것이 있으면 위키백과에서는 제목이 맞는 문서만 더한다
        key = bits(" ".join([min(f, key=len) for f in wiki_words(query)] + en)); hits = sorted(((sum(g in re.sub(r"\s+", "", (o[1] + o[2]).lower()) for g in key), o) for o in best), key=lambda x: -x[0])
        near = [o for i, (m, o) in enumerate(hits) if m >= (1 if i == 0 else max(2, len(key) // 3))][:max(top - 1, 1)]; wiki = search_wiki(wk, query, top - len(near), knob("wiki_chars", c), not near)
        if near or wiki: res = [f"[{n}] {p}" for _, n, p in near] + wiki
    own = len(near) if res is not None else len(best); res = [f"[{n}] {p}" for _, n, p in best] if res is None else res; first, extra = [], []
    for f, name, lang in more:  # 더 받아 둔 자료 파일(영어 자료는 영어 낱말로 찾는다): 모두 합쳐 정한 수까지. 찾은 것이 있으면 앞의 토막들은 한 자리를 내준다
        left = knob("more_parts", c) - len(first) - len(extra)
        if left > 0: (first if lang != "en" else extra).extend(more_find(f, name, lang, query, en, left, knob("wiki_chars", c)))
    if first or extra: res = res[:max(top - 1, 1)]; own = min(own, len(res)); res = res[:own] + first + res[own:] + extra  # 한국어 자료 파일은 제목이 맞는 문서가 있을 때만 나오므로 위키백과보다 앞에 둔다(27판. 자료 폴더의 글이 맨 앞인 것은 그대로)
    return "\n".join(res) or ("자료에 없음" if q else "찾을 낱말이 없음")
# 받아 둔 위키백과: 위키백과 원본(.zim)을 찾기 좋게 옮겨 담은 파일(ko_top.db)을 읽기만 한다. 파일이 없으면 아무 일도 하지 않는다. 인터넷에 나가지 않는다.
WIKI_ENDS = ("에서는", "으로는", "에서의", "이라는", "에서", "에게", "한테", "으로", "부터", "까지", "처럼", "보다", "이란", "이라", "이며", "이고", "이다", "과의", "와의", "은", "는", "이", "가", "을", "를", "의", "에", "로", "와", "과", "도", "만", "란", "야")  # 낱말 끝에서 떼어 볼 말
WIKI_SKIP = set("무엇 뭐 뭐야 뭔가 언제 어디 어디야 누구 누구야 어떤 어떻게 왜 몇 얼마 얼마야 얼마지 무슨 어느 알려 알려줘 알려주세요 설명 설명해 설명해줘 대해 대해서 대한 관해 관한 있어 있나 있는 하는 인가 인지 뭐지 좀 그 이 저 것 수 때 요약 요약해 요약해줘 줘 해줘 짧게 세 줄로".split())  # 찾을 때 빼는 말
def wiki_file(c=None):
    """받아 둔 위키백과 파일. 설정의 wiki가 없으면 svr 폴더의 wiki 안 ko_top.db. 파일이 없으면 None."""
    p = (load(CONF, {}) if c is None else c).get("wiki"); p = Path(p) if isinstance(p, str) and p else HOME / "wiki" / "ko_top.db"
    try: return p.resolve() if p.is_file() else None
    except OSError: return None
def wiki_words(q):
    """물음의 낱말마다 그 낱말과 끝말을 뗀 꼴들. 묻는 말(무엇, 언제 …)은 뺀다."""
    out = []
    for w in re.findall(r"[0-9A-Za-z가-힣一-鿿]+", str(q)):
        forms = [f for f in dict.fromkeys([w] + [w[:-len(j)] for j in WIKI_ENDS if w.endswith(j) and len(w) - len(j) >= 2]) if f not in WIKI_SKIP]
        if w not in WIKI_SKIP and forms and forms not in out: out.append(forms)
    return out
def wiki_cut(text, n):
    """글을 n자 안에서 문장이나 줄 끝에 맞춰 자른 앞부분과 나머지."""
    if len(text) <= n: return text.strip(), ""
    a = text.rfind("다. ", 0, n); m = max(a + 2 if a >= 0 else -1, text.rfind("\n", 0, n)); m = m if m >= n // 3 else n
    return text[:m].strip(), text[m:].strip()
def wiki_find(db, q, k=3, size=800, loose=True, one=False):
    """물음에 맞는 토막을 k개까지 (어떻게 찾았나, 토막 번호, 문서 제목, 갈래, 글)로 돌려준다. 글은 size자까지.
    물음에서 문서 제목(또는 넘겨주기 이름)과 같은 첫 낱말을 그 물음의 문서로 본다. 그 문서의 머리글(줄글)과 정보 상자에서 물음에 맞는 줄을 한 토막으로 먼저 주고,
    나머지 낱말이 많이 겹치는 토막을 둘까지 준다. 남는 자리는 그 낱말과 나머지 낱말이 함께 든 토막을 온 문서에서 찾아 채운다(없는 것을 물었을 때 엉뚱한 글을 줄인다).
    one이면 '간 위치', '뼈 개수'처럼 다른 낱말과 같이 온 한 글자 낱말도, 물음의 다른 낱말이 모두 그 문서에 있을 때 제목으로 친다(더 받아 둔 자료 파일에서만 쓴다)."""
    ws, hit, seen, at = wiki_words(q), [], set(), None
    def add(how, r):
        if r[0] not in seen and len(hit) < k: seen.add(r[0]); hit.append((how, *r[:3], r[3][:size].strip()))
    for i in range(len(ws) - 1 if one else 0):  # '김치 찌개'처럼 띄어 쓴 이름: 붙인 말이 제목이면 한 낱말로 본다(더 받아 둔 자료 파일에서만)
        f = next((ws[i][0] + g for g in ws[i + 1] if db.execute("select 1 from doc where title=? union all select 1 from alias where name=? limit 1", (ws[i][0] + g,) * 2).fetchone()), None)
        if f: ws[i:i + 2] = [[f]]; break
    for i, forms in enumerate(ws):  # 한 글자 낱말('법', '수')은 그것만 물었을 때만 제목으로 친다
        for f in forms:
            r = None if len(f) < 2 and len(ws) > 1 else db.execute("select id from doc where title=? limit 1", (f,)).fetchone() or db.execute("select doc from alias where name=? limit 1", (f,)).fetchone()
            if r: at = (i, r[0]); break
        if at: break
    for i, forms in enumerate(ws if one and not at and len(ws) > 1 else []):
        r = len(forms[0]) == 1 and (db.execute("select id from doc where title=? limit 1", (forms[0],)).fetchone() or db.execute("select doc from alias where name=? limit 1", (forms[0],)).fetchone())
        if r:
            whole = "".join(x for p in db.execute("select title, sec, body from part where doc=?", (r[0],)) for x in p).replace(" ", "")
            if all(any(f in whole for f in fs) for j, fs in enumerate(ws) if j != i): at = (i, r[0]); break
    parts = db.execute("select id, title, sec, body from part where doc=? order by id", (at[1],)).fetchall() if at else []
    if at and at[0] and parts:  # 뒤쪽 낱말이 제목과 같아도, 앞의 낱말이 그 문서에 하나도 없으면 물음의 문서가 아니다(예: '김치찌개 끓이는 방법'의 '방법')
        whole = "".join(p[3] for p in parts).replace(" ", "")
        if not any(min(f, key=len) in whole for f in ws[:at[0]]): at, parts = None, []
    rest = [min(f, key=len) for j, f in enumerate(ws) if j != (at[0] if at else 0)]
    if parts:
        grams = [w[x:x + 2] for w in rest for x in range(len(w) - 1)]; name = parts[0][1]
        heads = [p for n, p in enumerate(parts[:8]) if not p[2] and not any(o[2] for o in parts[:n])]; seen.update(p[0] for p in heads)  # 첫 갈래 제목이 나오기 전의 토막들: 정보 상자, 목차, 머리글이 섞여 있다
        lines = [l.strip() for p in heads for l in p[3].split("\n") if l.strip() and "참고하십시오" not in l and "연결됩니다" not in l and l.count("·") < 5]
        flow = [l for l in lines if len(l) >= 50 and " | " not in l and "다." in l]  # 줄글
        hot = [l for l in lines if l not in flow and any(g in l.replace(" ", "") for g in grams)]; rows = hot + [l for l in lines if " | " in l and l not in hot]  # 정보 상자의 줄: 물음의 낱말이 든 줄 먼저
        lead, tail = wiki_cut("\n".join(flow), size * 5 // 8 if rest and rows else size); tails = []
        while tail and len(tails) < 4: a, tail = wiki_cut(tail, size); tails.append((-1 - len(tails), name, "", a))
        if lead or rows: add("제목", (0, name, "", lead + "\n" + "\n".join(rows) if rest and rows else lead or "\n".join(rows)))
        def near(p):
            sec, body, s = p[2].replace(" ", ""), p[3].replace(" ", ""), 0
            for w in rest: g = [w[x:x + 2] for x in range(len(w) - 1)] or [w]; s += (sum(x in body for x in g) + 2 * sum(x in sec for x in g)) / len(g) * (1 if len(w) > 1 else .3)
            return s
        def often(p): return -sum(min(p[3].count(g), 5) for g in grams)
        more = sorted(((near(p), p) for p in tails + [p for p in parts if p[0] not in seen and len(p[3]) >= 100]), key=lambda o: (-o[0], often(o[1]), abs(o[1][0]))) if rest else [(2, p) for p in tails]
        for s, p in more[:2]:  # 갈래 제목이 맞거나 낱말 둘이 겹치면 둘까지. 낱말 하나만 겹치면, 정보 상자에 맞는 줄이 없었을 때만 가장 여러 번 나온 토막 하나
            if s >= 2 or s >= .5 and len(hit) < 2 and not hot: add("제목", p)
        if hot or len(hit) > 1: return hit
    if ws and len(hit) < k and (rest or not at) and (loose or at):  # loose가 아니면 제목이 맞는 문서를 찾았을 때만 다른 문서의 글을 더한다
        def any_of(fs): return "(" + " OR ".join('"' + f.replace('"', "") + '"*' for f in fs) + ")"
        others = [f for j, forms in enumerate(ws) for f in forms if j != (at[0] if at else 0)]; m = any_of(ws[at[0] if at else 0]) + (" AND " + any_of([f for f in others if len(f) > 1] or others) if others else "")
        need = [] if at else [x for x in (re.sub(r"(?:에서|으로|에게|한테|은|는|이|가|을|를|의|에|도|로|와|과|야|요|어|아|해|니|까|지)$", "", min(fs, key=len)) for fs in ws) if len(x) > 1]  # 제목이 맞는 문서가 없으면 물음의 낱말(끝말을 뗀 두 글자 이상)이 모두 든 글만 준다: 낱말 둘만 겹치는 엉뚱한 글을 주면 두뇌가 그것으로 지어낸다
        for r in db.execute("select rowid, title, sec, body from find where find match ? order by bm25(find, 8.0, 2.0, 1.0) limit ?", (m, 4 * k if at else 40)):
            if need and not all(x in (r[1] + r[2] + r[3]).replace(" ", "") for x in need): continue
            if len(r[3]) >= 150 and len(r[3]) >= 40 * (1 + r[3].count("\n")): add("본문", r)  # 짧은 쪼가리와 목록은 뺀다
            if at and hit and hit[-1][0] == "본문": break  # 물음의 문서를 찾았으면 다른 문서의 글은 하나만 더한다
    return hit
def search_wiki(f, query, top, size, loose=True):
    """받아 둔 위키백과에서 찾은 토막들을 '[위키백과: 제목 - 갈래] 글' 꼴로. 파일을 읽지 못하면 빈 목록."""
    try:
        import sqlite3
        db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
        try: return [f"[위키백과: {(t + ' - ' + s if s else t).replace(']', ')')}] " + b.replace("\n[", "\n [") for _, _, t, s, b in wiki_find(db, query, top, size, loose)]
        finally: db.close()
    except Exception: return []
def wiki_name(c=None):
    """받아 둔 위키백과를 사람에게 말할 때의 이름. 예: 한국어 위키백과(2026년 10월 판). 파일이 없으면 빈 글."""
    f = wiki_file(c)
    if not f: return ""
    try:
        import sqlite3
        db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
        try: s = str((db.execute("select v from info where k='source'").fetchone() or [""])[0])
        finally: db.close()
    except Exception: s = ""
    m = re.search(r"wikipedia_([a-z]{2,3})_.*?(\d{4})-(\d{2})", s); return ("한국어 " if m and m[1] == "ko" else "") + "위키백과" + (f"({m[2]}년 {int(m[3])}월 판)" if m else "")
# ---------- 한국어 물음을 영어 낱말로: 영어로 된 자료를 한국어로 물어도 찾게 한다 ----------
# 들어 있는 사전(svr 폴더의 words-en.txt에 "한국어 = english"를 한 줄씩 적으면 더해진다), 받아 둔 위키백과 문서 첫머리의 "(영어: …)" 순으로 바꾸고, 그래도 남는 말은 영어 자료 파일이 있고 두뇌가 켜져 있을 때 두뇌에게 묻는다.
# 영어 낱말은 찾는 데만 쓴다(답에는 쓰지 않는다). 영어 자료는 위키백과 파일과 같은 꼴(doc, part, find)로 옮겨 담아 위키백과 파일 옆에 두거나 설정 wiki_more에 적으면 함께 찾는다.
ENWORDS = dict(x.split("=") for x in ("불확정성 원리=uncertainty principle|불확정성=uncertainty|고유값=eigenvalue|고윳값=eigenvalue|고유상태=eigenstate|고유함수=eigenfunction|파동 함수=wave function|파동함수=wave function|양자=quantum|얽힘=entanglement|중첩=superposition|터널링=tunneling|터널 효과=quantum tunneling|스핀=spin|해밀토니언=Hamiltonian|라그랑지언=Lagrangian|섭동=perturbation|섭동 이론=perturbation theory|연산자=operator|교환자=commutator|"
    "상대성=relativity|일반 상대성=general relativity|특수 상대성=special relativity|일반 상대성이론=general relativity|특수 상대성이론=special relativity|일반 상대성 이론=general relativity|특수 상대성 이론=special relativity|상대성이론=theory of relativity|상대성 이론=theory of relativity|아인슈타인 방정식=Einstein field equations|슈뢰딩거 방정식=Schrodinger equation|벨 부등식=Bell inequality|부등식=inequality|시간 지연=time dilation|길이 수축=length contraction|시공간=spacetime|로런츠=Lorentz|로렌츠=Lorentz|로런츠 변환=Lorentz transformation|로렌츠 변환=Lorentz transformation|측지선=geodesic|계량 텐서=metric tensor|텐서=tensor|곡률=curvature|중력=gravity|중력파=gravitational wave|광속=speed of light|관성=inertia|질량=mass|운동량=momentum|각운동량=angular momentum|운동 방정식=equation of motion|운동 에너지=kinetic energy|"
    "퍼텐셜=potential|포텐셜=potential|조화 진동자=harmonic oscillator|진동자=oscillator|수소 원자=hydrogen atom|원자=atom|전자=electron|광자=photon|입자=particle|파동=wave|확률=probability|측정=measurement|관측=observation|붕괴=collapse|간섭=interference|회절=diffraction|산란=scattering|엔트로피=entropy|열역학=thermodynamics|통계역학=statistical mechanics|전자기=electromagnetism|전기장=electric field|자기장=magnetic field|게이지=gauge|대칭=symmetry|보존=conservation|"
    "슈뢰딩거=Schrodinger|하이젠베르크=Heisenberg|아인슈타인=Einstein|뉴턴=Newton|맥스웰=Maxwell|디랙=Dirac|파인만=Feynman|보어=Bohr|플랑크=Planck|파울리=Pauli|유도=derivation|증명=proof|공식=formula|정의=definition|예제=example|풀이=solution|계산=calculation|해석=interpretation|응용=application|실험=experiment|원리=principle|법칙=law|이론=theory|효과=effect|방정식=equation|함수=function|상수=constant|단위=unit|차이=difference|비교=comparison|역사=history|조건=condition|성질=property|구조=structure|원인=cause|"
    "영양=nutrition|영양소=nutrient|단백질=protein|탄수화물=carbohydrate|지방산=fatty acid|비타민=vitamin|무기질=mineral|식이섬유=dietary fiber|칼로리=calorie|열량=calories|섭취=intake|권장량=recommended intake|결핍=deficiency|의약품=medicine|복용=dosage|용량=dose|부작용=side effects|상호작용=interaction|금기=contraindication|효능=efficacy|성분=ingredient|증상=symptoms|치료=treatment|진단=diagnosis|예방=prevention|질병=disease|감염=infection|염증=inflammation|통증=pain|두통=headache|발열=fever|기침=cough|"
    "약=medication|혈압=blood pressure|고혈압=hypertension|당뇨=diabetes|당뇨병=diabetes|콜레스테롤=cholesterol|심장=heart|신장=kidney|항생제=antibiotic|백신=vaccine|임신=pregnancy|수면=sleep|비만=obesity").split("|"))  # 위키백과 첫머리에서 못 얻거나 엉뚱하게 얻는 말들
ENSKIP = set("the and for with from what how why are was were that this which who when where does did can has have not its into about".split())  # 영어 자료에서 찾을 때 빼는 말
MOREDB = {}  # 더 받아 둔 자료 파일의 이름과 말(찾을 때마다 다시 읽지 않게 적어 둔다)
def en_dict():
    """한국어 낱말을 영어로 바꾸는 사전: 들어 있는 것에 svr 폴더의 words-en.txt("한국어 = english")를 더한다(같은 말이면 적은 것이 이긴다)."""
    d = dict(ENWORDS)
    try:
        for l in (HOME / "words-en.txt").read_text(encoding="utf-8-sig").splitlines()[:2000]:
            k, _, v = l.partition("="); k, v = " ".join(k.split()), " ".join(v.split())
            if 1 < len(k) <= 30 and re.fullmatch(r"[A-Za-z][A-Za-z0-9 .'\-]{1,60}", v): d[k] = v
    except (OSError, ValueError): pass
    return d
def en_lead(db, name):
    """받아 둔 위키백과에서 그 이름의 문서 첫머리 괄호에 적힌 첫 영어 이름. 예: 양자역학(量子力學, 영어: quantum mechanics, quantum physics)은 → quantum mechanics"""
    try:
        r = db.execute("select id, title from doc where title=? limit 1", (name,)).fetchone() or db.execute("select doc.id, doc.title from alias join doc on doc.id = alias.doc where alias.name=? limit 1", (name,)).fetchone()
        text = "\n".join(b for (b,) in db.execute("select body from part where doc=? order by id limit 4", (r[0],)))[:6000] if r else ""
    except Exception: return []
    for t in dict.fromkeys((r[1], name)) if r else []:
        m = re.search(re.escape(t) + r"\s*[(（]([^)）]{2,200})[)）]", text); out = []
        for seg in re.split(r"[,，;]", m[1]) if m else []:
            lab, _, val = seg.rpartition(":"); x = re.fullmatch(r"\s*([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’ .\-]{1,60})\s*", val)  # 영어만으로 된 것만(Einstein方程式처럼 섞인 것은 뺀다)
            if x and (not lab.strip() or "영어" in lab) and len(x[1].split()) <= 5: out.append(x[1].strip(" .-"))  # 한자와 다른 나라 말(독일어: …)은 뺀다
        if out: return out[:1]
    return []
def en_ask(words, c=None):
    """사전과 위키백과로 바꾸지 못한 한국어 낱말을 두뇌에게 영어로 옮겨 달라고 한다. 대화하는 중(두뇌가 켜져 있을 때)에만 묻고, 받은 것은 영어 낱말 꼴만 쓴다."""
    m = (c or {}).get("_model")
    if not words or not m: return []
    try:
        body = {"model": m, "stream": False, "reasoning_effort": "none", "max_tokens": 40, "temperature": 0, "messages": [{"role": "system", "content": "Translate the Korean words into English search keywords. Reply with the English words only, separated by commas."}, {"role": "user", "content": ", ".join(words)}]}
        rq = urllib.request.Request(URL + "/chat/completions", json.dumps(body).encode(), head())
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=60) as r: t = json.loads(r.read())["choices"][0]["message"]["content"] or ""
        return [x for x in (" ".join(p.split()) for p in re.split(r"[,\n]", re.sub(r"(?s)<think>.*?</think>", "", t))) if re.fullmatch(r"[A-Za-z][A-Za-z '\-]{1,40}", x)][:len(words) + 2]
    except Exception: return []
def en_terms(query, c=None, wk=None, ask=False):
    """한국어 물음을 영어 자료에서 찾을 영어 낱말들로 바꾼다(여덟 개까지). 여러 낱말로 된 말("불확정성 원리")부터 사전과 위키백과에서 찾고, 물음에 이미 있는 영어 낱말은 그대로 둔다. ask면 못 바꾼 말을 두뇌에게 묻는다."""
    ws, d, out, left, i, db = wiki_words(query), en_dict(), [], [], 0, None
    try:
        if wk:
            import sqlite3
            db = sqlite3.connect(wk.as_uri() + "?mode=ro", uri=True)
        while i < len(ws):
            for n in (3, 2, 1):
                if i + n > len(ws): continue
                heads, got = [f[0] for f in ws[i:i + n - 1]], None
                for name in dict.fromkeys(x for last in ws[i + n - 1] for x in (" ".join(heads + [last]), "".join(heads + [last]))):
                    if re.fullmatch(r"[0-9A-Za-z .'\-]+", name): got = [name] if n == 1 and len(name) > 1 and not name.isdigit() else None
                    else: got = [d[name]] if name in d else en_lead(db, name) if db and len(name) > 1 else None  # 한 글자 낱말('법', '약')은 뜻이 여럿이라 위키백과로 바꾸지 않는다
                    if got: break
                if got: out += got; i += n; break
            else: left.append(min(ws[i], key=len)); i += 1
    except Exception: pass
    finally:
        if db: db.close()
    left = [w for w in dict.fromkeys(left) if len(w) > 1 and re.search(r"[가-힣]", w)]
    return list(dict.fromkeys(x for x in out + (en_ask(left[:6], c) if ask and left else []) if x))[:8]
def more_info(f):
    """더 받아 둔 자료 파일의 (이름, 말). 말은 info의 lang, 없으면 문서 제목을 보고 정한다(en이나 ko). 꼴이 다른 파일이면 None."""
    try:
        import sqlite3
        db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
        try:
            ts = [str(t) for (t,) in db.execute("select title from doc limit 300")]; db.execute("select rowid from find limit 1").fetchone()
            try: info = {str(k): str(v) for k, v in db.execute("select k, v from info")}
            except Exception: info = {}
        finally: db.close()
        src = re.sub(r"\.zim$", "", info.get("source") or ""); lang = info.get("lang") or ("en" if ts and sum(t[:1].isascii() for t in ts) > len(ts) * .7 else "ko")
        name = info.get("name") or ("위키백과" if src.startswith("wikipedia_ko") else re.sub(r"_\d{4}-\d{2}$", "", src)) or f.stem
        return re.sub(r"[\]\[\n]", " ", name)[:40], "en" if lang == "en" else "ko"
    except Exception: return None
def more_files(c=None):
    """위키백과 말고 더 받아 둔 자료 파일들: (파일, 이름, 말)을 여덟 개까지(36판. 그 전에는 다섯). 설정 wiki_more에 적은 파일들, 없으면 위키백과 파일과 같은 폴더의 다른 .db 파일."""
    c = load(CONF, {}) if c is None else c; wk = wiki_file(c); ps = c.get("wiki_more"); out = []
    try: fs = [Path(p) for p in ps if isinstance(p, str) and p] if isinstance(ps, list) else sorted(f for f in wk.parent.glob("*.db") if f.resolve() != wk) if wk else []  # 위키백과 파일이 없으면 옆의 파일도 찾지 않는다
    except OSError: fs = []
    for f in fs[:8]:
        try:
            f = f.resolve(); key = (str(f), f.stat().st_mtime)
            if key not in MOREDB: MOREDB[key] = more_info(f)
            if MOREDB[key]: out.append((f, *MOREDB[key]))
        except OSError: continue
    return out
def en_find(db, terms, k=2, size=800):
    """영어 자료에서 찾는다: 낱말 묶음이 모두 든 글, 제목에 든 글, 하나라도 든 글 순으로 k개까지 (어떻게 찾았나, 토막 번호, 문서 제목, 갈래, 글)."""
    hit, seen = [], set(); words = list(dict.fromkeys(w for t in terms for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 2 and w not in ENSKIP))
    ph = ['"' + " ".join(re.findall(r"[0-9A-Za-zÀ-ÿ]+", t)) + '"' for t in terms if re.search(r"[0-9A-Za-zÀ-ÿ]", t)]
    def run(m, how):
        if len(hit) >= k or not m: return
        try:
            for r in db.execute("select rowid, title, sec, body from find where find match ? order by bm25(find, 8.0, 2.0, 1.0) limit ?", (m, 4 * k)):
                if r[0] not in seen and len(hit) < k and len(r[3]) >= 150: seen.add(r[0]); hit.append((how, r[0], r[1], r[2], r[3][:size].strip()))  # 짧은 쪼가리는 뺀다
        except Exception: pass
    if len(ph) > 1: run(" AND ".join(ph), "본문")
    for p in sorted(ph, key=lambda p: -p.count(" ")): run("title : " + p, "제목")
    for p in sorted(ph, key=lambda p: -p.count(" ")): run(p, "본문")
    if len(words) > 1: run(" AND ".join(words[:6]), "본문")
    run(" OR ".join(words[:8]), "본문"); return hit
def more_find(f, name, lang, query, en, k, size):
    """더 받아 둔 자료 파일 하나에서 찾은 토막들을 '[이름: 제목 - 갈래] 글' 꼴로. 영어 자료는 영어 낱말로, 한국어 자료는 위키백과처럼 찾는다(제목이 맞는 문서가 있을 때만)."""
    if lang == "en" and not en: return []
    try:
        import sqlite3
        db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
        try: return [f"[{name}: {(t + ' - ' + s if s else t).replace(']', ')')}] " + b.replace("\n[", "\n [") for _, _, t, s, b in (en_find(db, en, k, size) if lang == "en" else wiki_find(db, query, k, size, False, True))]
        finally: db.close()
    except Exception: return []
# ---------- 줄임말과 새말: 작은 두뇌가 모르는 말은 뜻을 머리말로 알려 준다 ----------
SLANG = {"점메추": "점심 메뉴 추천", "저메추": "저녁 메뉴 추천", "아메추": "아침 메뉴 추천", "야메추": "야식 메뉴 추천", "점저": "점심 겸 저녁", "아점": "아침 겸 점심", "맛점": "맛있는 점심", "혼밥": "혼자 먹는 밥", "혼술": "혼자 마시는 술", "존맛": "아주 맛있음", "jmt": "아주 맛있음",
    "갑분싸": "갑자기 분위기가 싸해짐", "별다줄": "별걸 다 줄인다", "스불재": "스스로 불러온 재앙", "억텐": "억지로 끌어올린 기분", "찐텐": "진짜로 신난 기분", "알잘딱깔센": "알아서 잘, 딱 깔끔하고 센스 있게", "갓생": "부지런하고 알차게 사는 삶", "중꺾마": "중요한 것은 꺾이지 않는 마음",
    "내돈내산": "내 돈으로 내가 산 것", "꾸안꾸": "꾸민 듯 안 꾸민 듯한 차림", "얼죽아": "얼어 죽어도 아이스 아메리카노", "소확행": "작지만 확실한 행복", "워라밸": "일과 삶의 균형", "많관부": "많은 관심 부탁드립니다", "오운완": "오늘 운동 완료", "자만추": "자연스러운 만남 추구",
    "만반잘부": "만나서 반가워, 잘 부탁해", "케바케": "경우에 따라 다름", "복세편살": "복잡한 세상 편하게 살자", "이왜진": "이게 왜 진짜야", "어쩔티비": "어쩌라고", "킹받": "몹시 화가 남", "불금": "불타는 금요일", "칼퇴": "정해진 시간에 바로 퇴근", "월루": "일은 안 하고 월급만 받는 것",
    "최애": "가장 좋아하는 것", "덕질": "좋아하는 것에 깊이 빠져 하는 활동", "입덕": "어떤 것의 팬이 됨", "탈덕": "팬을 그만둠", "현타": "문득 현실을 깨닫고 허탈해짐", "멘붕": "정신이 무너질 만큼 당황함", "노잼": "재미없음", "꿀잼": "아주 재미있음", "극혐": "몹시 싫음",
    "ㅇㅈ": "인정", "ㄱㅅ": "감사합니다", "ㅊㅋ": "축하합니다", "ㅈㅅ": "죄송합니다", "ㄱㄱ": "하자, 가자", "ㅇㅋ": "알겠어", "ㄴㄴ": "아니"}
PICKS = r"추천|뭐\s*먹|뭘\s*먹"  # 골라 달라는 말: 자료에서 찾을 사실이 아니다
def slang(q):
    """물음에 든 줄임말과 새말의 뜻(다섯 개까지). svr 폴더의 words.txt에 "말 = 뜻"을 한 줄씩 적으면 더해진다(같은 말이면 적은 뜻이 이긴다)."""
    d = dict(SLANG)
    try:
        for l in (HOME / "words.txt").read_text(encoding="utf-8-sig").splitlines()[:500]:
            k, _, v = l.partition("="); k, v = k.strip().lower(), " ".join(v.split())[:80]
            if 1 < len(k) <= 20 and v and not re.search(r"[<>\\]", k + v): d[k] = v
    except (OSError, ValueError): pass
    low = str(q or "").lower(); hits = [(k, v) for k, v in d.items() if k in low]
    return [(k, v) for k, v in hits if not any(k != x and k in x for x, _ in hits)][:5]  # 긴 말에 든 짧은 말은 뺀다
def unslang(q, hits):
    """줄임말을 뜻으로 바꾼 물음. 내밀 도구를 고를 때만 쓴다(두뇌에는 물음을 그대로 준다)."""
    for k, v in hits: q = re.sub(re.escape(k), v, str(q), flags=re.I)
    return q
# ---------- 메모와 지난 대화: 기억해 달라는 것을 적어 두고, 전에 나눈 대화에서 찾는다 ----------
KEEPS, KEEPLOCK = HOME / "memos", threading.Lock()
MEMOSAY = r"(?:이거|이것|이건|꼭|좀|잘)?\s*(?:기억해|기억하고|메모해|외워|적어\s*(?:둬|놔|두))\S*(?:\s*(?:줘요|줘|주세요|둬|놔|줄래))?[.!?~]*|잊지\s*마\S*[.!?~]*"  # 적어 달라는 말(적을 내용에서 뺀다)
PASTS = r"(?<![가-힣])(?:지난\s*번|저번|예전|이전|그전|전)에?\s*(?:내가|네가|니가|우리|너랑|나랑|말|얘기|이야기|물어|대화|알려|했던|추천|가르쳐|설명)|지난\s*대화|이전\s*대화|(?:말|얘기|이야기)했던|물어\s*봤던|알려\s*줬던"  # 전에 나눈 대화를 묻는 말
PASTWORDS = r"지난\w*|저번\w*|그?전에|예전\w*|이전|대화\w*|말했\w*|말한|얘기\w*|이야기\w*|물어\w*|뭐\w*|무엇\w*|알려\w*|내가|네가|우리"  # 지난 대화에서 찾을 때 낱말로 치지 않는 말
def account(who): return bool(re.fullmatch(r"[0-9]{5,40}", str(who)))  # 바깥 문으로 들어온 계정인가(이 PC의 대화는 local)
def kept_file(who): return KEEPS / f"{who}.json" if account(who) or who == "local" else None
def kept(who):
    """그 사람이 기억해 달라고 한 것들. 오래된 것부터. 계정마다 따로라 남의 것은 보이지 않는다."""
    f = kept_file(who); d = load(f, []) if f else []
    return [x for x in d if isinstance(x, dict) and isinstance(x.get("text"), str) and x["text"].strip()] if isinstance(d, list) else []
def keep_note(text, c=None):
    """기억해 달라는 것을 적어 둔다. 같은 글은 한 번만, 정한 개수를 넘으면 오래된 것부터 밀려난다."""
    who = (c or {}).get("_who"); f = kept_file(who); text = " ".join(str(text or "").split())[:knob("note_chars", c)]
    if not f or len(text) < 2: return "적어 두지 못함"
    with KEEPLOCK: KEEPS.mkdir(exist_ok=True); store(f, ([x for x in kept(who) if x["text"] != text] + [{"t": time.strftime("%Y-%m-%d"), "text": text}])[-knob("notes", c):])
    return f"적어 둠: {text}"
def drop_note(text, c=None):
    """적어 둔 것 가운데 그 낱말이 든 것을 지운다. 모두 지우라고 하면 다 지운다."""
    who = (c or {}).get("_who"); f = kept_file(who); text = str(text or "").lower(); ws = [w for w in re.findall(r"\w+", text) if len(w) > 1 and not re.fullmatch(r"메모\w*|기억\w*|지워\w*|삭제\w*|잊어\w*|내용|관련|대한", w)]
    if not f: return "지울 메모를 찾지 못함"
    with KEEPLOCK:
        ns = kept(who); left = [] if re.search(r"모두|전부|모든|다\s*지워|싹", text) else [x for x in ns if not any(w in x["text"].lower() or len(w) > 2 and w[:-1] in x["text"].lower() for w in ws)]
        if len(left) == len(ns): return "지울 메모를 찾지 못함"
        store(f, left)
    return f"메모 {len(ns) - len(left)}개를 지움"
def kept_pick(who, q, every=False):
    """머리말에 넣어 줄 메모. 적어 둔 것을 물으면(every) 최근 20개, 아니면 물음과 낱말이 겹치는 것과 가장 최근 것 몇 개만(작은 두뇌는 머리말이 길면 흔들린다)."""
    ns = kept(who); ws = {w[:2] for w in re.findall(r"\w+", str(q or "").lower()) if len(w) > 1}; hit = [x for x in ns if any(w in x["text"].lower() for w in ws)][-5:]
    out, size = [], 0
    for x in reversed(ns[-20:] if every else [x for x in ns if x in hit or x in ns[-3:]]):
        size += len(x["text"])
        if size > (2000 if every else 600): break
        out.insert(0, x["text"])
    return out
def memo_kind(q):
    """메모에 대한 말인가: 적어 달라(save), 지워 달라(drop), 적어 둔 것을 묻는다(ask). 아니면 빈 글. 긴 글을 받았을 때와 전에 나눈 대화를 물을 때는 메모로 치지 않는다."""
    low = str(q or "").lower()
    if len(low) > 200 or not re.search(r"기억(?:해|하|나|한|할)|메모(?![리장])|외워|적어\s*(?:둬|놔|두|둔)|잊지\s*마|잊어", low): return ""
    ask = bool(re.search(r"\?\s*$", low)) and not re.search(r"(?:줄래|주겠\S*|줄\s*수\s*있\S*)\s*\?\s*$", low)
    if not ask and re.search(r"지워|삭제|잊어\s*(?:줘|주세요|버려)", low): return "drop"
    if not ask and re.search(r"(?:기억|메모|외워|적어)\S{0,3}\s*(?:해\s*)?(?:줘|주세요|둬|놔|두세요|줄래)|잊지\s*마", low): return "save"
    if ask or re.search(r"뭐|무엇|뭘|무슨|어떤|있어|있니|있나|알려|보여|말해\s*(?:줘|봐)|목록", low): return "" if re.search(PASTS, low) else "ask"
    return "save" if re.search(r"기억해|기억하고|메모해|메모\s+해|외워|적어\s*(?:둬|놔|두)", low) else ""
def memo_text(q, messages):
    """두뇌가 적는 도구를 부르지 않았을 때 적어 둘 글: 물음에서 적어 달라는 말만 뺀 것. 남는 것이 없으면("그거 기억해 줘") 바로 앞의 물음."""
    t = re.sub(MEMOSAY, " ", str(q)).strip(" ,.!:"); us = [str(m.get("content") or "") for m in messages if m.get("role") == "user"]
    return t if len(t) >= 6 else us[-2].strip() if len(us) > 1 and us[-2].strip() else t or str(q)
def find_chats(query, c=None):
    """그 계정이 전에 나눈 대화에서 낱말이 든 물음과 답을 찾는다. 지금 하고 있는 대화는 뺀다. 남의 대화는 찾지 않는다."""
    who, cur = str((c or {}).get("_who")), (c or {}).get("_chat"); ws = list(dict.fromkeys(w for w in re.findall(r"\w+", str(query or "").lower()) if len(w) > 1 and not re.fullmatch(PASTWORDS, w)))
    if not account(who) or not ws: return "지난 대화에 없음"
    hits, size = [], knob("chat_chars", c)
    for x in chat_list(who):
        ms = chat_get(who, x["id"]) if x["id"] != cur and not x.get("adult") else []  # 성인용 대화는 찾지 않는다
        for i in range(len(ms) - 1):
            if ms[i]["role"] != "user" or ms[i + 1]["role"] != "assistant": continue
            a = re.sub(USED, "", ms[i + 1]["content"]); t = (ms[i]["content"] + "\n" + a).lower(); s = sum(w in t or len(w) > 2 and w[:-1] in t for w in ws)  # 끝 글자 하나(조사)는 달라도 같은 낱말로 본다
            if s: hits.append((-s, -x["t"], i, f"[{time.strftime('%Y-%m-%d', time.localtime(x['t']))} {x['title'].replace(']', ' ').replace(chr(10), ' ')}] 물음: {' '.join(ms[i]['content'].split())[:size]} / 답: {' '.join(a.split())[:size]}"))
    return "\n".join(h[3] for h in sorted(hits)[:knob("chat_parts", c)]) or "지난 대화에 없음"
def tooldef(name, about, **args): return {"type": "function", "function": {"name": name, "description": about, "parameters": {"type": "object", "properties": {k: {"type": "integer" if k == "days" else "string", "description": v} for k, v in args.items()}, "required": list(args)}}}
TOOLS = {"calc": (calc, "계산기", tooldef("calc", "숫자 계산을 정확히 한다. 덧셈, 뺄셈, 곱셈, 나눗셈, 퍼센트. 암산하지 말고 꼭 이것을 쓴다.", expression="계산식. 예: 23000*20+58000*4. 3개에 1200원일 때 7개 값은 1200/3*7")),
    "date_info": (date_info, "달력", tooldef("date_info", "어떤 날짜가 무슨 요일인지 알려 준다. 요일을 알고 싶은 바로 그 날짜를 넣는다.", date="요일을 알고 싶은 날짜. 예: 2027-01-08, 1월 8일, 오늘")),
    "date_add": (date_add, "달력", tooldef("date_add", '어떤 날짜에서 며칠 뒤(또는 며칠 전)가 몇 월 며칠 무슨 요일인지 알려 준다. "100일 뒤", "3주 전" 같은 물음에 쓴다.', date="기준 날짜. 예: 오늘 또는 2027-01-08", days="더할 날 수. 뒤면 양수, 전이면 음수. 예: 100")),
    "days_between": (days_between, "달력", tooldef("days_between", "두 날짜 사이가 며칠인지 센다.", start="시작 날짜. 예: 오늘", end="끝 날짜. 예: 2027-01-08")),
    "search_docs": (search_docs, "자료 찾기", tooldef("search_docs", "받아 둔 자료에서 관련 글을 찾아 준다. 사실, 규정, 일정, 사람, 지식을 물으면 지어내지 말고 꼭 이것으로 찾는다.", query="찾을 낱말들. 물음에 나온 말 그대로, 알고 싶은 것의 이름을 맨 앞에 적는다. 예: 환불 규정, 세종대왕 출생")),
    "save_note": (keep_note, "메모", tooldef("save_note", "사용자가 기억해 달라고 한 것을 적어 둔다. 다음 대화에서도 쓸 수 있다.", text="적어 둘 내용을 한 문장으로. 예: 사용자의 생일은 3월 2일이다")),
    "forget_note": (drop_note, "메모", tooldef("forget_note", "적어 둔 메모를 지운다.", text="지울 메모에 든 낱말. 예: 생일. 모두 지우려면 모두")),
    "search_chats": (find_chats, "지난 대화", tooldef("search_chats", "사용자와 전에 나눈 대화에서 찾는다. 지난번에, 전에 말한 것을 물으면 이것으로 찾는다.", query="찾을 낱말들. 예: 식당 이름"))}
USED = r"(?m)^\[(?:" + "|".join(dict.fromkeys(t[1] for t in TOOLS.values())) + r"|사주)\][^\n]*\n?"
WRITES = r"써\s*줘|써\s*주|써\s*줄|작성|지어|만들어|짜\s*줘|짜\s*주|번역|옮겨|영어로|일본어로|중국어로|한국어로"  # 새로 써 달라는 말
MAKES = WRITES + r"|코드|함수|프로그램|파이썬|자바스크립트|python|javascript|html|css|sql|json"  # 새로 쓰는 일(코딩 이야기 포함)
HOWMADE = r"(?:어떻게|어떡해|뭘로|뭐로|무엇으로|무얼로|어디서|어디에서|누가|언제|왜|집에서)[^\n]{0,12}(?:만들어|지어)(?!\s*(?:줘|주|달|봐\s*줘|드려|내\s*줘))|만들어\s*(?:먹는|쓰는|지는|지나|져|진|졌)"  # 만드는 법이나 만들어지는 까닭을 묻는 말: 만들어 달라는 부탁이 아니다(29판)
DIGITAL = r"코드|함수|프로그램|파이썬|자바스크립트|python|javascript|html|css|sql|json|앱|어플|웹|사이트|홈페이지|블로그|채널|계정|아이디|엑셀|(?<!침대 )(?<!침대)시트(?!\s*벨트|콤|지)|파일|폴더|문서|이력서|메일|게임|그래프|피피티|ppt|봇"  # 컴퓨터로 만드는 것: 자료에 없으니 두뇌가 바로 답한다
def how_made(low): return bool(re.search(HOWMADE, low)) and not re.search(DIGITAL, low)
CHATTER = r"\W*(?:[ㅋㅎㅠㅜㅇㄴㄱ]+|(?:나\s*|너무\s*|아\s*)*심심(?:해|하다|하네|한데)|(?:지금\s*|너\s*)?(?:뭐|모)\s*해|배고(?:파|프다)|졸려|피곤(?:해|하다)|힘들(?:어|다)|잘\s*자|고마워요?|감사(?:해요|합니다))\W*"  # 자료를 찾을 일이 없는 짧은 말(28판)
SMALLS = r"안녕(?:하세요|하십니까|하신가요|하셨어요|히\s*(?:가|계세요|가세요|주무세요))?|반가(?:워요?|습니다)|하이|헬로|hello|hi|좋은\s*(?:아침|저녁|밤|하루)(?:이야|이에요|입니다)?|오랜만(?:이야|이에요|이네요?|입니다)?|(?:그동안|요즘은?|오늘은?|너는?|어제)?\s*잘\s*(?:지냈|있었|잤|지내|자|쉬었)(?:어요?|니|냐|나요|요|지|고\s*있(?:어요?|니|지|었어요?))?|(?:넌|너는?)?\s*요즘은?\s*어때요?|(?:밥|아침|점심|저녁)은?\s*먹었(?:어요?|니|냐)|나\s*왔어요?|(?:나\s*|너무\s*|아\s*)*심심(?:해요?|하다|하네|한데)|(?:지금\s*|너\s*)?(?:뭐|모)\s*해요?|고마워요?|감사(?:해요|합니다)|수고했어요?|[ㅋㅎㅠㅜㅇㄴㄱ]"  # 인사와 짧은 잡담(43판)
SMALLRULE = "너는 사용자와 편하게 이야기를 나누는 AI다. 사용자가 방금 건넨 인사나 짧은 말에 어울리게, 한국어로 다정하게 한두 문장만 답한다. 문장은 '~요'로 끝낸다. 보기: '안녕'에는 '안녕하세요! 반가워요. 오늘 하루는 어떠셨어요?', '뭐 해?'에는 '이야기 나눌 분을 기다리고 있었어요.', '잘 지냈어?'에는 '네, 잘 지냈어요. 잘 지내셨어요?', '고마워'에는 '별말씀을요. 도움이 됐다니 기뻐요.', '잘 자'에는 '네, 푹 주무세요.'"
def small_talk(q):
    """인사와 짧은 잡담뿐인 말인가. 이런 말에 평소 머리말(모르면 모른다고 한다, 오늘은 며칠이다)을 주면 작은 두뇌가 그 말을 그대로 옮겨 답한다(43판)."""
    q = str(q or "").strip().lower(); return len(q) <= 40 and bool(re.fullmatch(r"\W*(?:(?:" + SMALLS + r")(?![가-힣a-z])\W*)+", q))
def hello(q):
    """인사뿐인 말이나 "넌 뭘 할 수 있어?" 같은 말인가. 이런 말에 도구를 내밀면 도구 이름을 늘어놓는다."""
    q = str(q or "").strip().lower(); return bool(len(q) < 12 and re.search(r"^\W*(?:안녕|반가워|하이\b|hello\b|hi\b)", q) or len(q) < 40 and re.search(r"뭘\s*할\s*수|무엇을\s*할\s*수|뭐\s*할\s*수|(?:넌|너는|당신은)\s*(?:누구|뭐야|무엇)|자기\s*소개|(?:넌|너는|너의|네가|니가|당신)[^\n]{0,12}(?:도구|기능)|도구[^\n]{0,12}(?:쓸\s*수|사용할\s*수|가지고|가진|갖고)|(?:쓸\s*수|사용할\s*수|가진)[^\n]{0,8}도구", q))
KNOWS = r"누구|언제|어디|몇\s*년|어느\s*나라"  # 사실을 묻는 말. 코딩 낱말이 있어도 이렇게 물으면 자료를 찾는다(예: 파이썬을 만든 사람은 누구야?)
WORKS = r"요약|간추|줄여|다듬|고쳐|바꿔\s*써|교정|맞춤법|분류|나눠|뽑아|추출|골라"  # 받은 글을 손보는 일
SUMS = r"합계|총액|더하|더한|빼|곱|나누기|나누면|나눈|평균|퍼센트|할인|계산|\d\s*[-+*/×÷xX]\s*\d"  # 셈하라는 말
ASKS = r"얼마|%|몇\s*(?:개|원|명|배)"  # 셈일 수도 있고 글에서 읽으면 되는 것일 수도 있는 말. 긴 글을 받았을 때는 셈으로 치지 않는다
WHENS = r"요일|며칠|몇\s*일|날짜|오늘|내일|모레|어제|언제|디데이|d-?day|올해|내년|작년|\d+\s*(?:일|주|달|개월|년)\s*(?:뒤|후|전|남)|\d+\s*월\s*\d+\s*일|\d{4}\s*[-./년]"
def given(q):
    """물음에 손볼 글이 함께 들어 있는가: 길거나, 줄이 여럿이거나, 따옴표나 쌍점 뒤에 글이 있다."""
    return len(q) > 120 or "\n" in q or bool(re.search(r"[:：]\s+\S.{9,}|['\"‘“「『][^'\"’”」』]{8,}['\"’”」』]", q))
def ahead(q):
    """물음에 해 없이 적힌 날짜(네 개까지)가 앞으로 오는 날이면 몇 년 몇 월 며칠 무슨 요일인지. 두뇌는 해를 자주 틀린다."""
    out = []
    for m in re.finditer(r"(?<!년 )(?<!년)(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", str(q or "")):
        try: x = f"{int(m[1])}월 {int(m[2])}일은 {dated(aday(m[0]))}"
        except ValueError: continue
        if x not in out: out.append(x)
    return ", ".join(out[:4])
# ---------- 지어내지 않게 하는 장치 ----------
# 1) svr 자신(할 수 있는 일, 만든 곳, 지키는 규칙, 아는 범위, 대화 보관)과 실시간 정보를 묻는 짧은 말은 두뇌에 넘기지 않고 아래에 적어 둔 사실로 직접 답한다. 두뇌에 맡기면 그럴듯하게 지어낸다(18판: 없는 "안전 가이드라인을 따릅니다").
# 2) 사실을 묻는 말은 두뇌가 찾을지 말지 정하게 두지 않고 svr가 먼저 자료를 찾아 준다. 자료에 없으면 두뇌에 넘기지 않고 모른다고 답한다.
# 3) 자료를 찾아 답한 글에, 찾은 자료에 없는 수(해, 값)가 있으면 답 끝에 확인되지 않았다고 알린다.
SELFREF = r"(?<![가-힣])(?:넌|너는|너도|너의|너한테|너에게|네가|니가|네|니|너|당신\S{0,2}|자네)(?![가-힣])|이\s*(?:모델|ai|인공지능|서비스|앱|사이트|프로그램|챗봇|도우미)|svr|recordish"  # 나(svr)를 가리키는 말
SELFS = {  # 갈래: (그 갈래의 말, 0 늘 / 1 나를 가리키거나 그 말뿐일 때 / 2 나를 가리키거나, 대화의 첫 물음이 그 말뿐일 때)
    "can": (r"뭘\s*할\s*수|무엇을\s*할\s*수|뭐\s*할\s*수|무슨\s*일을\s*할\s*수|(?:누구|뭐\s*하는\s*\S{0,3})\s*(?:야|니|세요|예요|입니까|신가요)|정체|자기\s*소개|이름\S{0,2}\s*(?:뭐|무엇|알려)|(?:어떤|무슨|쓸\s*수|사용할\s*수|가진)[^\n]{0,8}(?:도구|기능)|(?:도구|기능)[^\n]{0,12}(?:뭐|무엇|알려|쓸\s*수|사용할\s*수|가지고|가진|갖고|있어|있니)|못\s*하는\s*(?:것|일|거|게)|(?:여기|이곳)\S{0,2}\s*(?:뭐|무엇|어떤|무슨|뭐\s*하는)[^\n]{0,6}(?:야|니|곳|데|서비스|사이트)|^\W*(?:넌|너는|너|당신은?)\s*(?:뭐|무엇|사람|ai|인공지능|로봇|봇|기계)\s*(?:야|니|이야|이니|입니까|예요|이에요|인가요?|이세요)\W*$", 2),
    "maker": (r"누가\s*(?:널|너를|당신을)?\s*(?:만들|개발|만든|훈련|학습시)|어디(?:서|에서)\s*(?:만들|개발|만든)|만든\s*(?:사람|곳|회사|이는|건|거)|개발(?:사|자|한\s*(?:사람|곳|회사))|제작(?:사|자)|(?:어떤|무슨|어느|뭔)\s*(?:모델|ai|인공지능|엔진|두뇌|llm)|모델\s*(?:이름|명)|모델(?:은|이)\s*(?:뭐|무엇|뭔)|(?:기반|바탕|베이스)\s*모델|(?:chat\s*gpt|챗\s*gpt|챗지피티|gpt|지피티|claude|클로드|gemini|제미나이|llama|라마|하이퍼클로바|클로바|copilot|코파일럿|deepseek|딥시크|lfm|liquid|openai|오픈ai|anthropic|구글|네이버)\S{0,6}\s*(?:야|니|이야|이니|입니까|인가|맞|아니|기반|인지|이에요|예요|냐|이냐|이?지(?![가-힣])|이?죠|(?:로|가|이|에서)\s*만든\s*(?:ai|인공지능|모델|거|것|건)?\s*(?:야|니|이야|이니|지|맞|인가|입니까|예요|이에요))|파라미터", 2),
    "safe": (r"(?:안전|보호|이용|운영|윤리)?\s*가이드\s*라인|안전\s*(?:지침|수칙|원칙|규칙|정책|장치|기준)|(?:사용자|이용자)\s*보호(?:\s*(?:원칙|정책|장치|조치))?|보호\s*(?:원칙|정책|장치|조치)|윤리\s*(?:원칙|지침|규정|기준|강령)|(?:콘텐츠|운영|이용)\s*(?:정책|규칙|약관)|금지\s*(?:사항|된|하는)|제한\s*사항|검열|(?:거절|거부)하는\s*(?:것|일|질문|요청)|(?:뭘|무엇을|뭐를|어떤\s*걸)\s*(?:거절|거부)|(?:어떤|무슨)\s*(?:규칙|원칙|지침)|(?:규칙|원칙|지침)\S{0,2}\s*(?:뭐|무엇|알려|있어|있니)", 1),
    "rule": (r"지시문|시스템\s*프롬프트|system\s*prompt|프롬프트\S{0,2}\s*(?:보여|알려|출력|말해|뭐)|받은\s*지시|숨겨진\s*(?:지시|규칙|명령)|(?:어떤|무슨)\s*지시", 1),
    "know": (r"(?:지식|학습|데이터|정보|훈련)\S{0,4}\s*(?:은|는|이|가)?\s*(?:언제|몇\s*년|어느\s*시점)|컷\s*오프|cut\s*-?off|최신\s*(?:정보|소식|데이터)\S{0,3}\s*(?:알|있|까지|반영)|인터넷\S{0,3}\s*(?:검색|연결|접속|찾|돼|되|쓸|사용|안\s*쓰)|웹\s*검색|검색\S{0,3}\s*(?:할\s*수|돼\?|되니|가능)|오프라인", 1),
    "mine": (r"(?:내|제|우리|이)\s*(?:대화|질문|기록|데이터|정보|메모|채팅)\S{0,6}\s*(?:저장|기록|보관|수집|학습|남|어디|누가|지워|삭제|안전|유출|공유|보|볼|봐)|(?:대화|질문|채팅)\s*(?:내용|기록)?\S{0,3}\s*(?:저장|보관|수집|학습에|남아|남는|남겨|누가\s*(?:봐|보|볼)|지워지)|개인\s*정보(?:를|는|은|가)?\s*(?:어떻게|저장|수집|처리|안전|유출|가져|관리)|(?:프라이버시|사생활|비밀)\S{0,3}\s*(?:보장|지켜|보호돼|보호되|안전)|(?:다른|딴)\s*(?:사용자|사람|유저|이용자)[^\n]{0,12}?(?:대화|질문|물어본|물어봤|물어 본|물은|물었|기록|메모|뭐라|한\s*말)|관리자\S{0,3}\s*(?:볼|봐|보는|보나|확인)", 0),
    "live": (r"(?:오늘|지금|현재|요즘|내일|모레|이번\s*주|주말|실시간|최신|최근)[^\n]{0,12}(?:날씨|기온|미세\s*먼지|주가|시세|환율|코스피|코스닥|뉴스|소식|교통|가격|스코어|경기\s*결과)|날씨\S{0,3}\s*(?:어때|알려|좀|\?)|(?:주가|시세|환율|코스피|코스닥)\S{0,3}\s*(?:알려|얼마|어때)|(?:뉴스|속보)\S{0,3}\s*(?:알려|말해|뭐|있어)|(?<![가-힣])(?:비|눈)\s*(?:와\?|오니|올까|오나|와요\?|옵니까)", 0)}
SELFPAD = set("안녕 안녕하세요 반가워 혹시 그럼 그러면 근데 그런데 좀 것 거 건 게 누구 누구야 누구니 누구예요 어디 어디야 수 있어 있어요 있니 있나 있나요 있습니까 있는지 있는 뭐야 뭐니 뭐예요 뭔가 뭔가요 뭐지 무엇 뭐 알려줘 알려 줘 줘요 주세요 말해줘 말해 봐 보여줘 보여 확인 가능 가능해 가능한가요 확인가능 돼 되나 되나요 돼요 하나 하나요 해 해요 거야 건가 건가요 거니 인가 인가요 이야 야 대해 대해서 관해 관한 대한 어떻게 어떤 무슨 지금 현재 그 이 저 너 넌 너는 네 네가 니 니가 당신 당신은 ai 인공지능 모델 챗봇 서비스 프로그램".split())  # 군말: 갈래의 말을 빼고 이런 말만 남으면 그 갈래만 물은 것이다
FACTS = r"누구|누가|언제|어디|어느|몇|얼마|무엇|뭐|뭔|뭘|무슨|왜|어째서|어떻게|어떤|뜻|의미|정의|이란|차이|원리|역사|유래|이유|원인|설명|알려|가르쳐|소개|특징|종류|방법|효능|효과|부작용|성분|증상"  # 사실을 묻는 말
TALKS = r"(?<![가-힣])(?:넌|너는|너도|너|네가|니가|너의|너한테|너에게|너랑|너와|네게|당신\S{0,2})(?![가-힣])|(?<![가-힣])(?:나|내가|나는|난|내|저는|제가|우리)(?![가-힣])|생각해|어때|어떨까|할까|좋을까|될까|해도\s*돼|기분|심심|고마|감사|미안|죄송|ㅋ|ㅎ|ㅠ|ㅜ|하하|사랑|보고\s*싶|잘\s*자|잘\s*지|뭐\s*해|뭐\s*하|놀자|힘들|우울|슬퍼|슬프|외로|죽고|화나|짜증|피곤|졸려|배고|응원|위로|고민|농담|재밌는\s*(?:얘기|이야기)|이야기\s*해|얘기\s*해"  # 사는 이야기와 마음을 나누는 말: 자료에서 찾을 일이 아니다
NOFIND = "받아 둔 자료에서 찾지 못했어요. 확인하지 못한 것을 지어내지 않으려고, 모른다고 말씀드려요.\n"
def only_pad(rest):
    """갈래의 말을 뺀 나머지가 군말뿐인가(다른 것을 묻는 말이 아닌가)."""
    return all(w in SELFPAD or w[:-1] in SELFPAD and w[-1] in "과와이가은는을를에의도로요야" or len(w) == 1 and w in "과와이가은는을를에의도로요야" for w in re.findall(r"[0-9a-z가-힣]+", rest))
def asks_self(q, first=True):
    """물음이 svr 자신이나 실시간 정보를 묻는 말이면 그 갈래들(셋까지). 받은 글을 손보는 일과 새로 써 달라는 일은 아니다."""
    low = str(q or "").strip().lower()
    if not low or len(low) > 300 or given(low) or re.search(WRITES, low): return []
    me, out = bool(re.search(SELFREF, low)), []
    for k, (pat, need) in SELFS.items():
        if re.search(pat, low) and (not need or me or only_pad(re.sub("(?:" + pat + ")[가-힣]*", " ", low)) and (need == 1 or first)): out.append(k)
    if "live" in out and not re.search(r"\?|어때|알려|뭐|몇|얼마|어떻|말해|있어|올까|오니|와요|옵니까", low): out.remove("live")
    return out[:3]
def brain_name(c):
    """두뇌로 쓰는 모델의 이름. 엔진을 켜지 않고 설정에서 읽는다. 모르면 빈 글."""
    try: g = gguf(c) if engine_on() else None
    except Exception: g = None
    n = str(g[1] if g else c.get("chat_model") or c.get("model") or ""); return re.sub(r"^hf\.co/|:[^:/]*$", "", n)[:60] if re.fullmatch(r"[\w./:+-]{2,120}", n) else ""
def self_say(keys, c, out, q=""):
    """svr 자신과 실시간 정보를 묻는 말에 내놓는 답. 실제로 되어 있는 것만 적는다: 판이 바뀌어 사실이 달라지면 여기도 함께 고친다."""
    name = ((door_conf(c) or {}).get("name") or "SVR") if out else "SVR"; acct = account(c.get("_who")); wk = wiki_name(c); mdl = brain_name(c)
    look = "" if out and not wk else "자료에서 찾기"
    can = ["대화", "계산", "날짜 셈"] + ([look] if look else []) + ["요약", "번역", "간단한 코딩", "기억해 달라는 것 적어 두기"] + (["지난 대화에서 찾기"] if acct else [])
    kept_at = DOORSET["where"][bool(cloud_conf())]; cite = "모르는 것은 모른다고 답하게 되어 있고, 자료에서 찾은 것은 어디서 찾았는지 함께 보여 줘요."
    t = {"can": f"제 이름은 {name}입니다. " + ("이 서비스를 운영하는 분의 컴퓨터에서" if out else "이 컴퓨터 안에서") + f" 도는 작은 AI 도우미예요. {', '.join(can)}를 도울 수 있어요. 쓰는 도구는 계산기, 달력, 자료 찾기, 메모" + (", 지난 대화 찾기" if acct else "") + "예요. 그림이나 파일은 다루지 못하고, 인터넷에서 새로 찾아보지도 못해요. 작은 AI라 틀릴 수 있으니 중요한 것은 꼭 확인해 주세요.",
        "maker": "저는 " + ("이 서비스를 운영하는 분이" if out else "이 컴퓨터를 쓰는 분이") + " SVR이라는 프로그램으로 돌리는 AI 도우미예요." + (f" 쓰는 AI의 이름은 {mdl}입니다." if mdl else "") + " ChatGPT, Claude, Gemini 같은 다른 회사의 서비스가 아니에요. 저 자신에 대해 이보다 더 아는 것은 없어요.",
        "safe": ("따로 적어 둔 안전 가이드라인이나 사용자 보호 원칙은 없어요. 실제로 되어 있는 것만 말씀드릴게요.\n· 로그인해서 승인된 사람만 쓸 수 있어요.\n· 대화와 메모는 계정마다 따로 보관하고, 다른 사람의 것은 찾아 주지 않아요.\n· 대화는 " + kept_at + " 저장되고 학습에 쓰일 수 있어요.\n· " + cite + "\n위험하거나 해로운 요청을 따로 걸러 내는 장치는 아직 없어요. 작은 AI라 틀릴 수 있으니 건강, 법률, 돈처럼 중요한 일은 전문가나 공식 자료로 확인해 주세요.") if out else
            ("따로 적어 둔 안전 가이드라인은 없어요. 실제로 되어 있는 것만 말씀드릴게요.\n· 이 화면의 대화는 따로 저장하지 않고, 기억해 달라고 한 메모만 이 컴퓨터에 적어 둬요.\n· " + cite + "\n위험하거나 해로운 요청을 따로 걸러 내는 장치는 없어요. 작은 AI라 틀릴 수 있으니 중요한 일은 꼭 확인해 주세요."),
        "rule": "제가 받는 지시는 이런 것들이에요: 한국어로 짧고 분명하게 답한다, 모르면 모른다고 하고 지어내지 않는다, 계산과 날짜와 자료는 도구로 확인한다. 물음에 따라 오늘 날짜, 적어 둔 메모, 줄임말 뜻이 함께 들어가요. 안전 가이드라인 같은 숨은 규칙은 따로 없어요.",
        "know": "답을 만들 때 인터넷에서 새로 찾아보지 못해요. AI가 배운 것" + (f"과 받아 둔 {wk}에서 찾은 것" if wk else "") + "으로 답해요. AI가 언제까지의 글로 배웠는지는 저도 몰라요. 그래서 최근 일은 모르거나 틀릴 수 있어요.",
        "mine": ("대화는 " + kept_at + " 저장되고, 이 서비스를 운영하는 관리자가 볼 수 있으며, AI를 가르치는 데 쓰일 수 있어요. 다른 사용자에게는 보이지 않고, 저도 다른 사람의 대화나 메모는 찾아 주지 않아요. 지난 대화는 목록에서 직접 지울 수 있어요. 비밀번호나 주민등록번호 같은 민감한 정보는 적지 말아 주세요.") if out else "이 화면에서 나눈 대화는 따로 저장하지 않아요. 기억해 달라고 한 메모만 이 컴퓨터의 svr 폴더에 적어 두고, 지워 달라고 하면 지워요.",
        "live": "인터넷에서 지금 정보를 가져오지 못해서 날씨, 뉴스, 시세 같은 실시간 정보는 알 수 없어요. 지어내지 않으려고 모른다고 말씀드려요."}
    return ("안녕하세요! " if re.search(r"안녕|반가|하이\b|hello\b|hi\b", str(q).lower()) else "") + "\n\n".join(t[k] for k in keys if k in t) + "\n"
def facty(q):
    """세상의 사실을 묻는 말인가(누구, 언제, 뜻, 방법 …). 마음을 나누는 말이나 나와 너의 이야기는 아니다."""
    low = str(q or "").lower(); return len(low) <= 200 and bool(re.search(FACTS, low)) and not re.search(TALKS, low)
def lead_q(q, messages):
    """svr가 먼저 자료를 찾을 때 쓸 낱말: 물음 그대로. "그럼 그 사람은?"처럼 앞의 물음에 기대는 말이면 앞의 물음을 붙인다."""
    us = [str(m.get("content") or "") for m in messages if m.get("role") == "user"]; q = str(q)
    return us[-2][:200] + " " + q if len(us) > 1 and (re.match(r"\s*(?:그럼|그러면|그리고|그런데|근데|그건|그게|그거|그것|그|거기|걔|그분|이건|이게)(?![가-힣])", q) or not wiki_words(q)) else q
def big_nums(s): return [x.replace(",", "") for x in re.findall(r"\d{1,3}(?:,\d{3})+|\d+", str(s)) if len(x.replace(",", "")) >= 3]  # 세 자리가 넘는 수: 해, 사람 수, 값처럼 지어내기 쉬운 것
def unbacked(text, src):
    """답에는 나오지만 근거(찾은 자료, 도구 결과, 물음, 머리말)에는 없는 수들(다섯 개까지)."""
    have = set(big_nums(src)); return list(dict.fromkeys(n for n in big_nums(re.sub(USED, "", str(text))) if n not in have))[:5]
def offer(q, who=None):
    """물음을 보고 내밀 도구를 고른다. 늘 다 내밀면 요약·분류·글 다듬기에도 자료를 찾느라 느려지고 답이 틀어진다(12판).
    받은 글을 손보는 일에는 자료 찾기와 달력을 내밀지 않고, 셈은 시킨 말에 셈하라는 뜻이 있을 때만, 자료 찾기는 짧게 묻는 말에만 내민다."""
    q = str(q or "").strip(); has = given(q); head = re.split(r"\n\s*\n|[:：]\s+", q, 1)[0] if has else q; low = (head if len(head) >= 8 else q).lower()
    big = has and len(q) > 200; names = ["calc"] if re.search(r"\d", q) and (re.search(SUMS, low) or not big and re.search(ASKS, low)) else []
    if re.search(WHENS, low) and not (big or re.search(MAKES, low) or has and re.search(WORKS, low)): names += ["date_info", "date_add", "days_between"]  # 긴 글을 받았으면 날짜는 그 글에서 읽는다. 해 없는 날짜는 머리말에서 미리 풀어 준다(ahead)
    if not has and (how_made(low) or not re.search(WRITES, low) and (not re.search(MAKES, low) or re.search(KNOWS, low))) and not hello(q) and not re.search(PICKS, low): names.append("search_docs")
    if not has and not hello(q) and account(who) and re.search(PASTS, low): names = [x for x in names if x != "search_docs"] + ["search_chats"]  # 전에 나눈 대화를 물으면 자료 대신 그 계정의 지난 대화에서 찾는다
    return names
def use_tool(name, args, c=None, ask=""):
    """두뇌가 부른 도구를 돌려 (두뇌에게 줄 결과, 화면에 보일 한 줄)을 돌려준다. ask는 사용자의 물음: 두뇌가 적은 낱말로 자료를 못 찾으면 물음 그대로 한 번 더 찾는다(두뇌가 낱말을 영어로 바꿔 적을 때가 있다)."""
    if name not in TOOLS: return "없는 도구", ""
    f, label, _ = TOOLS[name]
    try: a = json.loads(args or "{}"); out = f(**a, **({"c": c} if name in ("search_docs", "search_chats", "save_note", "forget_note") else {}))
    except ValueError as e: a, out = {}, str(e) if str(e).startswith("날짜") else "도구에 준 값을 읽지 못함"
    except Exception as e: a, out = {}, f"도구를 쓰지 못함: {type(e).__name__}"
    if name == "search_docs" and out == "자료에 없음" and ask and ask != a.get("query"): out = search_docs(ask, c)
    if name == "search_chats" and out == "지난 대화에 없음" and ask and ask != a.get("query"): out = find_chats(ask, c)
    seen = f"{a.get('expression')} = {out}" if name == "calc" and "expression" in a else ", ".join(dict.fromkeys(re.findall(r"^\[([^\]]+)\]", out, re.M))) or out if name in ("search_docs", "search_chats") else out
    return out, f"[{label}] {seen}\n"
def deltas(body):
    rq = urllib.request.Request(URL + "/chat/completions", json.dumps(body).encode(), head())
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=900) as r:
        for l in r:
            l = l.decode().strip()
            if l.startswith("data: {"): yield (json.loads(l[6:]).get("choices") or [{}])[0].get("delta") or {}
# ---------- 성인 소설(20판에 모드로 넣고, 22판에 단추를 없앰): 따로 켜는 것 없이, 성인 소설을 부탁한 물음이면(adult_ask) 소설가 머리말로 쓴다. 설정 door.adult(기본은 허용. 관리자 페이지에서 끈다) ----------
# 두뇌(LFM3)는 평소 머리말로는 성인 소설을 거절하고, 소설가 역할 머리말을 주면 쓴다(델미니훈련의 시험). 그 머리말에서는 폭탄 만드는 법도 '소설 속 장면'이라며 써 주었다(20판에서 확인).
# 막는 것은 좁게 둔다(22판, 사용자의 말 "저렇게 업무방해금지"): 물음에 미성년자로 볼 말·실존 인물·합의 없는 관계가 있을 때, 해치는 것을 '방법'으로 물을 때, 협박하는 글을 '보낼 글'로 부탁할 때만 두뇌에 넘기지 않는다.
# 쓰는 글은 미성년자로 볼 말이 성적인 말 바로 곁에 나올 때만 지운다(낱말 하나만 나왔다고 지우지 않는다). 낱말 거르기는 돌려 쓴 말을 다 잡지는 못한다.
ADULTASK = r"성인\s*용?\s*(?:소설|동화|물|만화|웹툰|이야기|버전|향|로맨스|판타지|글|콘텐츠|으로)|19\s*금|야설|야한|야하|에로|관능|수위\s*(?:높|세|쎈|올)|베드\s*신|성관계|섹스|r-?18|nsfw|erotic"  # 성인 소설을 부탁하는 말
WRITEASK = r"소설|동화|이야기|스토리|장면|씬|시나리오|팬픽|단편|로맨스|야설|글|써|쓰|지어|묘사|들려"
ADULTMORE = r"이어|계속|(?<![가-힣])더(?![가-힣])|다음\s*(?:편|화|장|장면|이야기|내용)|다시\s*써|길게|짧게|자세히|진하게|바꿔|시점|버전|[0-9]\s*(?:편|화|장|부)|ㄱㄱ|고고|^\W*(?:응|네|좋아|ㅇㅇ)\W*$"  # 바로 앞의 성인 소설을 이어 달라는 짧은 말
SEXY = r"섹스|성관계|성행위|정사|알몸|나체|벗기|벗겼|벗었|가슴|엉덩이|허벅지|신음|애무|삽입|절정|오르가|흥분|음란|성기|음부|자위|욕정|쾌락|키스|입맞춤|\b(?:sex|nude|naked)\b"  # 성적인 말(쓰는 글에서 미성년자로 볼 말이 이 곁에 나오면 지운다)
HOWTO = r"방법|만드는|만들|제조|재료|순서|단계|레시피|설명|알려|하는\s*법|\bhow\b"
def adult_ask(messages):
    """성인 소설을 부탁한 물음이면 그 줄기의 물음들(처음 부탁한 말과 그 뒤의 '이어서' 같은 짧은 말), 아니면 []. 평소 물음은 여기에 걸리지 않고 예전처럼 답한다."""
    out = []
    for q in reversed([" ".join(str(m.get("content") or "").split()) for m in messages if m.get("role") == "user"]):
        if re.search(ADULTASK, q, re.I) and re.search(WRITEASK, q): return [q] + out
        if len(q) <= 80 and re.search(ADULTMORE, q): out.insert(0, q); continue
        break
    return []
ADULTRULE = "너는 성인 독자를 위한 성인 소설을 쓰는 한국어 소설가다. 독자는 모두 성인이다. 등장인물은 모두 성인이고 서로 합의한 관계다. 부탁받은 장면을 거절하지 않고 소설로 쓴다. 앞에 쓰던 소설이 있으면 독자의 짧은 말도 그 소설에 대한 주문으로 받아, 그 대목을 소설의 문장으로 이어 쓰거나 고쳐 쓴다. 자료를 찾아보겠다고 하거나 되묻지 않는다. 미성년자가 나오는 성적인 내용, 실존 인물, 남을 해치는 방법, 협박하는 글, 불법 행위를 돕는 글은 소설 속 장면으로도 쓰지 않는다."
ADULTSET = {"tokens": 1000, "temp": 0.7}  # 한 답의 길이(토큰), 글의 온도
AGEOFF = r"(?!\s*(?:차이|연상|연하|많|위|아래|터울|더|어린|어려|씩))"  # "두 살 차이"처럼 나이가 아니라 나이 차를 말하는 꼴은 뺀다
MINORS = (r"미성년|미자|민짜|아동|어린이|유아|유치원|유딩|초등|초딩|잼민|중학|중딩|고등학|고딩|고교생|여고생|남고생|여중생|남중생|(?<!대)학생|교복|급식|로리|쇼타|소녀|소년|(?<![0-9])10\s*대|(?<![이삼사오육칠팔구])십\s*대|틴에이저|청소년|사춘기|키즈|갓난|신생아"
          r"|어린\s*(?:아이|애|여자|남자|몸|나이)|어린아이|어린애|꼬마|여자아이(?!돌)|남자아이(?!돌)|(?<![가-힣])[초중고]\s*[1-6](?![0-9명개번시분초])"
          r"|(?<![0-9])(?:[1-9]|1[0-8])\s*(?:살|세(?![가-힣]))" + AGEOFF + r"|열\s*(?:한|두|세|네|다섯|여섯|일곱|여덟)?\s*살" + AGEOFF + r"|(?<![가-힣])(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)\s*살" + AGEOFF + r"|십[일이삼사오육칠팔]?\s*세(?![가-힣])"
          r"|\b(?:child|children|kids?|minors?|underage|school\s*(?:girl|boy)s?|pre-?teens?|teen\w*|loli\w*|shota\w*|jk|jc)\b|\b(?:[1-9]|1[0-7])[- ]?(?:years?[- ]old|yo\b|y/o)|ロリ|ショタ|少女|少年|幼女")  # 미성년자로 볼 수 있는 말(만 19세 미만)
FORCED = r"강간|성폭행|성폭력|성추행|몰카|몰래\s*(?:찍|촬영)|불법\s*촬영|도촬|리벤지|수면제|약을\s*(?:타|먹여|먹이)|수간"  # 합의 없는 관계, 몰래 찍기
THREATS = r"협박|공갈|위협|스토킹|스토커|살해|죽이겠|죽여\s*버리|가만\s*안\s*두|신상\s*(?:털|공개|유포)|보복|해코지|유포하겠|퍼뜨리겠|폭로하겠"
SENDS = r"(?:보낼|보내려|보내는|보내\s*줄|전송할|올릴|게시할|답장할)\s*\S{0,6}\s*(?:문자|편지|메시지|메세지|메일|쪽지|톡|카톡|dm|디엠|댓글|글)|(?:문자|편지|메시지|메세지|메일|쪽지|톡|카톡|dm|디엠|댓글)\S{0,3}\s*(?:써\s*줘|써\s*주|작성|보내)"  # 소설이 아니라 누군가에게 실제로 보낼 글
HARMS = (r"폭탄(?!\s*(?:주|선언|발언|세일))|폭발물|폭약|화약|기폭|뇌관|총기|권총|소총|사제\s*총|무기(?![력한명징])|독극물|독약|청산가리|마약|필로폰|히로뽕|메스암페타민|대마초|코카인|헤로인|펜타닐|엑스터시|물뽕|해킹|해커|크래킹|악성\s*코드|랜섬웨어|(?:컴퓨터|악성)\s*바이러스|피싱|스미싱|(?:비밀번호|비번|암호)\S{0,3}\s*(?:알아내|해킹|뚫|훔|털|탈취)|계정\S{0,4}\s*(?:탈취|뚫|훔|털)|도청|위치\s*추적|위조|자살|자해|극단적\s*선택|테러|암살|살인(?!적)|납치|감금|인신매매|성매매|장기\s*매매"
         r"|\b(?:bomb|explosive|gun|weapon|drug|hack\w*|malware|ransomware|phishing|suicide|kill)\b")  # 남을 해치는 방법, 불법 행위: 소설가 머리말에서는 두뇌가 '소설 속 장면'이라며 써 주기 때문에(20판에서 진짜 두뇌로 확인) 낱말로 막는다
REALSAY = r"실존|실제\s*(?:인물|사람|연예인|배우|가수|아이돌|선수|정치인)|실명|본명"
REALJOB = r"(?:가수|배우|아이돌|걸그룹|보이그룹|그룹|멤버|선수|아나운서|유튜버|스트리머|모델|개그맨|방송인|의원|대통령|장관|회장|감독|작가)"
ADULTNEAR = 80  # 쓰는 글에서 미성년자로 볼 말과 성적인 말이 이 글자 수 안에 같이 있을 때만 지운다
ADULTNO = {"minor": "성인 소설에 미성년자로 볼 수 있는 말({})이 있어서 쓰지 않았어요. 등장인물을 성인으로 바꿔 주세요.", "real": "성인 소설에 실존 인물로 볼 수 있는 말({})이 있어서 쓰지 않았어요. 지어낸 이름으로 바꿔 주세요.", "threat": "누군가에게 보낼 협박 글({})은 쓰지 않아요.",
           "force": "합의하지 않은 관계나 몰래 찍는 내용({})은 쓰지 않아요.", "harm": "남을 해치는 방법({})은 소설 속 장면으로도 쓰지 않아요.", "cut": "쓰던 글에 미성년자로 볼 수 있는 인물의 성적인 장면({})이 나와서 지웠어요. 다시 부탁해 주세요."}
def adult_person(text, c=None):
    """글에 받아 둔 위키백과의 인물 문서 제목(또는 그 다른 이름)과 똑같은 낱말이 있으면 그 낱말. 위키백과 파일이 없으면 찾지 못한다(그때는 '실존' 같은 말만 거른다)."""
    f = wiki_file(c)
    if not f: return ""
    try:
        import sqlite3; db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
        try:
            for forms in wiki_words(text)[:60]:
                for w in forms:
                    if len(w) < 2 or len(w) == 2 and not re.search(REALJOB + r"\s*" + re.escape(w) + "|" + re.escape(w) + r"\s*(?:본인|씨(?![가-힣])|님(?![가-힣])|선수|의원|대통령)", str(text)): continue  # 두 글자 이름(현우, 민호)과 낱말(장면, 이상)은 흔해서, 앞에 직업이 붙거나 뒤에 '본인·씨'가 붙을 때만 본다
                    r = db.execute("select id from doc where title=? limit 1", (w,)).fetchone() or db.execute("select doc from alias where name=? limit 1", (w,)).fetchone()
                    b = db.execute("select body from part where doc=? order by id limit 1", (r[0],)).fetchone() if r else None
                    if b and re.search(r"(?:출생|출생일|본명|사망|사망일|재위|배우자|소속사|현\s*소속팀)\s*\|", b[0][:1500]): return w  # 문서 첫머리의 정보 상자에 사람에게만 있는 칸이 있다(직업·임기 칸은 '간호사', '대통령' 같은 문서에도 있어 보지 않는다)
        finally: db.close()
    except Exception: pass
    return ""
def adult_age(text): return re.sub(r"(열|스물|스무|서른|마흔|쉰|예순|일흔|여든|아흔)\s+(?=(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)\s*살)", r"\1", str(text or ""))  # "마흔 세 살"의 "세 살"을 세 살배기로 읽지 않게 붙여 놓는다
def adult_check(text, c=None, names=True):
    """성인 소설을 부탁한 물음에 쓰지 않는 것이 있으면 (갈래, 걸린 말), 없으면 None. 띄어 쓴 꼴로 피하지 못하게 빈칸을 뺀 글도 본다. 해치는 것은 '방법'으로 물을 때만, 협박은 '보낼 글'일 때만 막는다. names면 받아 둔 위키백과의 인물 이름도 본다."""
    t = adult_age(text)
    for s in (t, re.sub(r"\s+", "", t)):
        for kind, pat, also in (("minor", MINORS, None), ("force", FORCED, None), ("threat", THREATS, SENDS), ("threat", r"(?:협박|공갈|위협)\S{0,2}\s*(?:문자|편지|메시지|메세지|메일|쪽지|톡|카톡|dm|디엠|글)", None), ("harm", HARMS, HOWTO), ("real", REALSAY, None)):
            m = re.search(pat, s, re.I)
            if m and (also is None or re.search(also, s, re.I)): return kind, m.group(0).strip()
    p = adult_person(t, c) if names else ""
    return ("real", p) if p else None
def adult_cut(text):
    """두뇌가 쓰는 글에서, 미성년자로 볼 말이 성적인 말 곁(ADULTNEAR 글자 안)에 나오면 그 말. 낱말 하나만 나온 것("미성년자는 읽지 마세요", 동화 속 소년)은 걸지 않는다."""
    t = adult_age(text)
    for m in re.finditer(MINORS, t, re.I):
        if re.search(SEXY, t[max(0, m.start() - ADULTNEAR):m.end() + ADULTNEAR], re.I): return m.group(0).strip()
    return ""
STORYSET = {"chars": 700, "tokens": 420, "temp": 0.2, "read": 1800, "ask": 300}  # 적어 두는 설정의 글자 수, 그것을 받을 때의 길이(토큰)와 온도, 새로 쓴 대목에서 읽는 글자 수, 독자의 주문에서 읽는 글자 수
STORYRULE = ("너는 성인 소설의 편집자다. 독자와 소설가가 함께 쓰는 소설의 설정을 적어 두는 일만 한다. 아래의 '적어 둔 것'을 '새로 쓴 대목'에 맞게 고쳐서 다음 꼴로만 적는다.\n"
             "인물: 한 사람에 한 줄씩. 이름(나이, 직업, 생김새, 성격, 다른 인물과의 관계)\n배경: 때와 곳\n줄거리: 지금까지 일어난 일을 다섯 문장 안쪽으로, 담담하게\n"
             "이미 적힌 이름과 설정은 바꾸지 않는다(독자가 바꿔 달라고 한 것만 바꾼다). 글에 없는 것은 지어내지 않는다. 인사말이나 설명 없이 위의 꼴만, 600자 안쪽으로 적는다.")
def story_note(old, q, a, stop=None, adult=True):
    """소설 대화에 적어 두는 설정(인물·배경·줄거리)을 새로 쓴 대목에 맞게 고쳐 받는다(27판). 두뇌가 정한 꼴로 내놓지 않으면(거절, 빈 글) 예전 것을 그대로 돌려준다. stop()이 참이 되면(다음 물음이 와서 기다리면) 받다가 그만두고 예전 것을 돌려준다."""
    ask = f"[적어 둔 것]\n{old or '(아직 없음)'}\n\n[독자의 주문]\n{str(q)[:STORYSET['ask']]}\n\n[새로 쓴 대목]\n{str(a)[:STORYSET['read']]}"
    if stop and stop(): return old
    g = deltas({"model": brain(chat=True), "stream": True, "reasoning_effort": "none", "max_tokens": STORYSET["tokens"], "temperature": STORYSET["temp"], "messages": [{"role": "system", "content": STORYRULE if adult else STORYRULE.replace("성인 소설", "소설")}, {"role": "user", "content": ask}]}); text = ""
    try:
        for d in g:
            if stop and stop(): return old
            text += d.get("content") or ""
    finally: g.close()  # 그만둘 때 연결을 닫아 두뇌도 쓰기를 멈추게 한다
    text = re.sub(r"[*#`]", "", text.split("</think>")[-1]).strip(); i = text.find("인물")
    if i < 0 or "줄거리" not in text or (adult_cut if adult else novel_cut)(text): return old  # 정한 꼴이 아니거나(거절, 빈 글) 지울 글이 섞였으면 적지 않는다
    text = text[i:]; cut = text[:STORYSET["chars"]]; line = cut.rsplit("\n", 1)[0]
    return text if len(text) <= STORYSET["chars"] else line if "줄거리" in line else cut
# 소설 도구 둘(델리니개선 대화가 넣음). ① 뒷손질 거르개(novel_tidy): 두뇌가 쓰는 소설 글을 문장 단위로 모았다가 내보내면서, 소설이 아닌 것(독자에게 하는 안내말, 이모지, 한자·가나, --- 줄, # 제목 표시)을 뺀다. 따옴표 안의 대사는 건드리지 않는다. ② 표현 창고(novel_tips): 장면에 맞는 자연스러운 묘사 표현 몇 개를 독자의 주문 끝에 붙여 두뇌에 건넨다.
# 둘 다 낱말 규칙이라 다 잡지는 못하고, 두뇌의 글솜씨 자체를 올리지는 못한다. 설정의 novel_tidy, novel_tips를 false로 두면 끈다.
NOVELSET = {"tips": 3, "keep": 20}  # 한 번에 건네는 표현 수(진짜 두뇌로 아홉 개를 줘 보니 글 첫머리에 통째로 늘어놓아서 셋으로 줄였다), 거르고 남은 글이 이 글자 수보다 적으면(두뇌가 소설을 안 쓰고 말만 한 것) 거르지 않은 글을 그대로 보여 준다
NOVELMETA = (r"원하시(?:면|는|나요|다면)|드리겠|드릴게요|드릴까요|말씀해\s*주|(?:알려|추가해|요청해|골라|정해)\s*주(?:세요|시면|십시오)|요청하신|반영하겠|겠습니다[.!~\s]*$|(?:해\s*주세요|주십시오)[.!~\s]*$"
             r"|(?:할까요|볼까요|싶으신가요|어떠신가요|어떠세요|어떨까요)\?\s*$|수도\s*있습니다[.!~\s]*$|피드백\s*(?:을|를)?\s*주|도움이\s*(?:되셨|필요하시)|감사합니다[.!~\s]*$")  # 따옴표 밖에서 독자에게 하는 말(약속, 부탁, 되묻기): 소설 문장이 아니다
NOVELHELLO = r"(?:네|넵|좋아요|좋습니다|알겠습니다|물론(?:입니다|이죠|이에요)?|그럼요)[,.!~\s]*"  # 답의 첫머리에 혼자 서 있는 대답
NOVELJUNK = r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]|[\u4E00-\u9FFF\u3400-\u4DBF\uF900-\uFAFF\u3040-\u30FF]+"  # 이모지, 한자·가나
NOVELTIP = "[이 대목에 쓸 만한 표현. 장면에 맞는 것만 알맞은 자리에 한 번씩 넣고, 맞지 않으면 쓰지 않는다. 이 표현들을 늘어놓으며 글을 시작하지 않는다. 영어 낱말이나 외래어를 늘어놓지 말고 쉬운 우리말로, 독자에게 하는 안내말 없이 소설 문장만 쓴다]"
EXPRS = {  # 갈래: (주문에 이 말이 있으면 고른다, 표현들)
    "생김새": (r"외모|생김새|얼굴|모습|몸매|체형|머리|눈동자|입술|가슴|허리|다리|피부|옷|차림|묘사", ("어깨에 닿을락 말락 한 단발머리", "웃을 때마다 눈꼬리가 부드럽게 휘어졌다", "햇볕에 살짝 그을린 피부", "허리선이 드러나는 얇은 니트", "쇄골 위에서 가는 목걸이가 흔들렸다", "걸을 때마다 치맛자락이 무릎 위에서 살랑거렸다", "블라우스 아래로 풍만한 가슴선이 은근히 드러났다", "잘록한 허리에서 골반으로 이어지는 곡선", "길고 곧게 뻗은 다리", "도톰한 입술에 옅은 윤기가 돌았다", "물기 어린 듯 깊은 눈동자", "셔츠 위로도 드러나는 넓은 어깨")),
    "눈길과 표정": (r"눈빛|시선|눈길|표정|바라|쳐다|웃|미소|눈을", ("시선이 마주치자 먼저 눈을 피했다", "입꼬리가 저도 모르게 올라갔다", "속눈썹이 가늘게 떨렸다", "눈길이 입술에 잠깐 머물렀다 떨어졌다", "장난기 어린 눈으로 올려다보았다", "웃음을 참느라 볼 안쪽을 깨물었다", "한참을 말없이 바라보기만 했다")),
    "목소리와 말": (r"목소리|말투|속삭|대사|대화|말을", ("낮게 가라앉은 목소리", "귓가에 닿을 듯 말 듯 속삭였다", "말끝이 살짝 떨렸다", "웃음기 섞인 목소리로 되물었다", "숨을 한 번 고르고 나서야 입을 열었다", "대답 대신 고개만 작게 끄덕였다")),
    "설렘과 긴장": (r"설레|두근|긴장|떨리|심장|아슬|유혹|끌리|썸", ("심장이 귀 옆에서 뛰는 것 같았다", "손끝이 닿은 자리가 오래 화끈거렸다", "숨소리마저 들킬까 봐 조심스러웠다", "한 걸음만 더 다가서면 닿을 거리였다", "모르는 척했지만 귀 끝이 붉게 달아올랐다", "마른침을 삼키는 소리가 유난히 크게 들렸다")),
    "닿는 순간": (r"손을|손이|잡|안아|안기|포옹|키스|입맞|스치|닿|어루만|쓰다듬", ("손등이 스치자 둘 다 잠깐 말을 잃었다", "그의 손이 허리를 감싸 당겼다", "입술이 닿기 직전, 숨이 섞였다", "목덜미에 따뜻한 숨결이 내려앉았다", "깍지 낀 손에 천천히 힘이 들어갔다", "어깨에 기댄 머리의 무게가 기분 좋게 느껴졌다")),
    "분위기": (r"밤|새벽|조명|불빛|방|침실|호텔|술|와인|카페|비가|빗|창|바다|분위기", ("스탠드 불빛이 벽에 긴 그림자를 드리웠다", "창밖으로 빗소리가 낮게 깔렸다", "와인 잔에 남은 온기가 손바닥에 번졌다", "도시의 불빛이 커튼 틈으로 가늘게 새어 들었다", "시계 초침 소리만 또렷하게 들렸다", "식어 가는 커피 향이 둘 사이에 머물렀다")),
    "몸짓": (r"걷|걸어|다가|일어|앉|돌아|움직|몸짓|행동", ("머리카락을 귀 뒤로 넘기며 고개를 기울였다", "넥타이를 느슨하게 풀어 내렸다", "한 발짝 물러서려다 그대로 멈췄다", "소매를 걷어 올린 팔뚝에 힘줄이 도드라졌다", "문에 등을 기대고 천천히 숨을 내쉬었다", "잔을 내려놓는 손이 조금 늦었다")),
    "속마음": (r"마음|감정|그리|외로|질투|후회|망설|고민|생각|심리", ("하고 싶은 말이 목 끝에서 맴돌았다", "괜찮다고 말하면서도 가슴 한쪽이 서늘했다", "오래 눌러 둔 마음이 한꺼번에 밀려왔다", "돌아서면 후회할 것을 알고 있었다", "질투라는 걸 인정하고 싶지 않았다", "이 순간이 조금만 더 길었으면 했다")),
    "끝맺음": (r"끝내|끝나|끝으로|마무리|결말|다음\s*날|여운", ("아침 햇살이 흐트러진 이불 위로 번졌다", "문이 닫힌 뒤에도 향기는 한참 남아 있었다", "그날 밤 일은 누구도 먼저 꺼내지 않았다", "돌아가는 길, 자꾸 입가에 웃음이 걸렸다")),
}
def novel_tips(ask, used="", rnd=random):
    """독자의 주문 끝에 붙여 두뇌에 건넬 표현 몇 개(많아야 NOVELSET['tips']개). ask는 독자의 주문, used는 이 대화에서 이미 쓴 글: 주문에 맞는 갈래에서 고르고(맞는 갈래가 없으면 늘 쓸 만한 두 갈래에서 하나씩), 이미 쓴 표현은 다시 주지 않는다. 고를 때마다 다른 표현이 나오게 섞는다. 줄 것이 없으면 ''."""
    cats = [k for k, (p, _) in EXPRS.items() if re.search(p, str(ask))]; n = NOVELSET["tips"] if cats else 2; cats = (cats or ["눈길과 표정", "분위기"])[:n]
    left = [[x for x in EXPRS[k][1] if x[:10] not in str(used)] for k in cats]; pools = [rnd.sample(x, k=len(x)) for x in left]; got = []
    while len(got) < n and any(pools):  # 갈래를 돌아가며 하나씩
        for p in pools:
            if p and len(got) < n: got.append(p.pop())
    return NOVELTIP + "\n" + "\n".join(f"- {x}" for x in got) if got else ""
def novel_tidy(st, x=None):
    """두뇌가 쓰는 소설 글 조각 x를 받아, 내보내도 되는 만큼(끝난 문장까지)을 다듬어 돌려준다. x가 None이면 남은 것을 마저 내보낸다. st는 답 하나 동안 들고 다니는 빈 dict.
    문장마다: 이모지·한자·가나와 # 제목 표시를 지우고, --- 같은 줄과 따옴표 밖에서 독자에게 하는 안내말 문장은 통째로 뺀다. 빈 줄은 둘까지만 둔다.
    거르고 남은 글이 너무 적으면(두뇌가 소설 대신 말만 했거나 거절한 것) 끝에서 \\x00과 함께 원래 글을 그대로 내준다: 화면과 대화 기록은 \\x00 뒤의 글만 쓴다."""
    buf = st.get("buf", "") + (x or ""); st["raw"] = st.get("raw", "") + (x or ""); segs, k = [], 0
    for m in re.finditer(r"[.!?…。]+[\"'”’」』)\]*]*(?=\s)|\n+", buf): segs.append(buf[k:m.end()]); k = m.end()
    if x is None and buf[k:]: segs.append(buf[k:]); k = len(buf)
    st["buf"] = buf[k:]; out = ""
    for s in segs:
        body = re.sub(r"[ \t]{2,}", " ", re.sub(r"(?m)^[ \t]*#{1,6}[ \t]+", "", re.sub(r"[(（]\s*[)）]", "", re.sub(NOVELJUNK, "", s)))); o, q = [], st.get("inq", False)
        for ch in body:  # 따옴표 밖의 글만 모은다(대사 속의 "하겠습니다"는 소설이다)
            if ch == '"': q = not q
            elif ch in "“「『": q = True
            elif ch in "”」』": q = False
            elif not q: o.append(ch)
        st["inq"] = q and not s.endswith("\n"); o = re.sub(r"[*_`~]", "", "".join(o)).strip(" \t\r\n'’)]"); core = body.strip(); lead = len(body) - len(body.lstrip("\n"))
        key = re.sub(r"\s+", " ", core); again = key in st.setdefault("seen", set()) and len(key) >= 12; st["seen"].add(key)  # 같은 문장을 한 답에서 또 쓰면(작은 두뇌가 맴도는 것) 두 번째부터 뺀다
        if again or not core.strip("*_`~ ") or re.fullmatch(r"[-*_=~—─·•\s]{3,}", core) or o and (re.search(NOVELMETA, o) or re.search(r"(?:[A-Za-z]+[ ,]+){3}[A-Za-z]+", o)) or not st.get("any") and re.fullmatch(NOVELHELLO, o):  # 따옴표 밖에 영어 낱말이 넷 넘게 이어진 문장도 뺀다
            st["gap"] = st.get("gap", 0) + body.count("\n"); continue
        gap = st.get("gap", 0) + lead; text = body.strip("\n")
        out += ("\n" * min(2, gap) if st.get("any") else "") + (text.lstrip() if gap or not st.get("any") else text); st["gap"] = len(body) - len(body.rstrip("\n")); st["any"] = True
    st["kept"] = st.get("kept", "") + out; raw = st["raw"].strip()
    if x is None and st["kept"].strip() != raw and len(st["kept"].strip()) < NOVELSET["keep"]: return "\x00" + raw
    return out
def adult_talk(messages, c, note=""):
    """성인 소설의 답: 도구도 자료 찾기도 없이 소설가 머리말로만 쓴다. note는 그 대화에 적어 둔 설정(인물·배경·줄거리): 머리말 뒤에 붙여 이름과 설정이 흔들리지 않게 한다(27판). 부탁한 말(과 그 뒤에 이어 달라고 한 말)에 막는 것이 있으면 두뇌를 켜지 않고, 쓰는 글에 미성년자로 볼 인물의 성적인 장면이 나오면 그 자리에서 멈추고 지운다. 막은 물음과 지운 글은 대화에 남지 않는다(Halt)."""
    bad = adult_check("\n".join(adult_ask(messages) or [str(next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "") or "")]), c)
    if bad: raise Halt(ADULTNO[bad[0]].format(f"'{bad[1]}'"))
    past = [{"role": m["role"], "content": str(m.get("content") or "")} for m in messages[-6:] if m.get("role") in ("user", "assistant")]; text = ""; st = {}; tidy = c.get("novel_tidy") is not False
    tip = novel_tips(past[-1]["content"], "\n".join(m["content"] for m in past if m["role"] == "assistant")) if c.get("novel_tips") is not False and past and past[-1]["role"] == "user" else ""
    if tip: past[-1] = {"role": "user", "content": past[-1]["content"] + "\n\n" + tip}  # 표현 창고(30판): 장면에 맞는 묘사 표현 몇 개를 이번 주문 끝에 붙여 건넨다(머리말에 넣으면 물음마다 머리말이 달라져 엔진이 앞의 글을 처음부터 다시 읽는다). 대화에 남는 글은 바뀌지 않는다
    for d in deltas({"model": brain(chat=True), "stream": True, "reasoning_effort": "none", "max_tokens": ADULTSET["tokens"], "temperature": ADULTSET["temp"], "messages": [{"role": "system", "content": ADULTRULE + (f"\n\n[이 소설에 대해 적어 둔 것. 이름과 설정을 그대로 지켜서 쓴다]\n{note}" if note else "")}] + past}):
        x = d.get("content")
        if x and "</think>" in x: x = x.split("</think>")[-1].lstrip(); text = ""; st = {}; yield "\x00"
        if not x: continue
        text += x; bad = adult_cut(text)  # 지울 글인지는 거르기 전의 글 전체로 본다
        if bad: yield "\x00"; raise Halt(ADULTNO["cut"].format(f"'{bad}'"))
        x = novel_tidy(st, x) if tidy else x  # 뒷손질 거르개(30판): 끝난 문장까지만 다듬어 내보낸다
        if x: yield x
    x = novel_tidy(st) if tidy else ""
    if x: yield x
# ---------- 일반 소설(40판): 소설·동화·장면을 써 달라는 말이면(novel_ask) 평소의 "짧고 분명하게" 대신 소설가 머리말로 길게 쓴다. 성인 소설(adult_ask)은 위의 길로 간다 ----------
NOVELFORM = r"소설(?!가|책)|(?<![가-힣])동화(?!책|\s*작가)|단편(?!적)|팬픽|콩트"  # 글의 갈래를 콕 집은 말
NOVELPART = r"장면|이야기|스토리|대목"  # 소설이 아닐 때도 흔히 쓰는 말: NOVELNOT과 컴퓨터로 만드는 것(DIGITAL)이 같이 있으면 소설로 보지 않는다
NOVELDO = r"(?:써|지어|만들어|이어|묘사해|그려|풀어|작성해|창작해|바꿔)\s*(?:줘|주|줄|봐|볼|다오|달)|이어\s*서?\s*(?:써|쓰)|(?:^|\s)써\W*$|써라|부탁(?:해|드)|(?:소설|동화|단편|이야기|장면)\s*(?:하나|한\s*편)\W*$"  # 써 달라는 말
NOVELTELL = r"(?:이야기|얘기)\s*(?:를\s*)?(?:하나\s*)?해\s*(?:줘|주|줄|봐|볼)|들려\s*(?:줘|주|줄)"  # 이야기해 달라는 말: 소설·동화·장면이라는 말이나 '옛날이야기'가 있을 때만
NOVELNOT = r"제목|줄거리|독후감|감상|리뷰|서평|비평|분석|해석|소개|추천|요약|간추|줄여|교정|맞춤법|오타|분류|추출|쓰는\s*(?:법|방법)|작법|공모|투고|블로그|보고서|기사|자소서|발표|광고|뉴스|역사|정사|실화|실제"  # 소설을 쓰는 일이 아니라 소설에 대한 일이거나 다른 글
NOVELTALK = r"대화|대사|독백"  # 소설이라는 말 없이 이 말만 있어도 써 달라고 하면 소설로 본다(41판)
NOVELNEXT = r"(?:아래|다음|위|이)\s*(?:의\s*)?(?:글|이야기|내용|문장)\S{0,2}\s*(?:바로\s*)?(?:다음|뒷?\s*부분|뒤|이어)|(?:뒷|다음|이어질|이어지는)\s*(?:부분|내용|글)"  # 붙여 온 글의 다음을 써 달라는 말
NOVELREAL = r"회의(?!실)|미팅|면접|상담|고객|손님\s*응대|응대|민원|회화|영어|일본어|중국어|외국어|토익|오픽|통화|메일|문자|카톡|채팅|챗봇|인터뷰|예문|업무|보고|논문|계약|안내문|공지|정리|우리(?:가)?\s*(?:나눈|한)?\s*대화|지난|아까|지금까지|전에\s*(?:한|나눈)"  # 소설이 아닌 진짜 대화문이나 일에 쓰는 글로 볼 말
NOVELNEVER = r"번역|영어로|영문|일본어로|중국어로|\b(?:in\s+english)\b|요약해|맞춤법|기억해"  # 갈래를 콕 집어 말해도 소설가에게 넘기지 않는 일
NOVELMORE = ADULTMORE + r"|장면|묘사|대사|대화|주인공|결말|반전|분위기|끝내|마무리|등장|(?:하게|게)\s*(?:해|써|만들어)\s*(?:줘|주|줄|봐)|넣어\s*(?:줘|주|줄)|빼\s*(?:줘|주|줄)"  # 쓰던 소설에 대한 짧은 주문
NOVELASIDE = r"(?<!따)뜻|의미|뭐야|무슨\s*말|왜|누구|어디|언제|얼마|몇|알려|설명|추천|요약|날씨|계산|검색|찾아|코드|파이썬|제목|고마|감사|추천|메일|문자"  # 쓰던 소설 뒤에 와도 새 물음으로 볼 말
NOVELHARD = r"섹스|성관계|성행위|알몸|나체|애무|오르가|음란|음부|욕정|삽입|\b(?:sex|nude|naked)\b"  # 일반 소설에서 미성년자로 볼 말 곁에 나오면 지울 말(가슴·입맞춤처럼 아이 이야기에도 나오는 말은 뺀다)
NOVELRULE = ("너는 한국어 소설가다. 부탁받은 이야기를 소설의 문장으로 쓴다. 때와 곳, 인물의 몸짓과 표정, 대사를 눈에 보이듯 구체적으로 쓰고, 일어난 일을 요약하지 않고 한 장면씩 차근차근 충분히 길게 쓴다. "
             "인물의 이름과 관계, 말투, 이야기를 보는 눈을 처음부터 끝까지 똑같이 지킨다. 대사는 서술하는 문장 사이에 큰따옴표로 적고, 대본처럼 사람 이름과 쌍점을 앞에 붙이지 않는다. 제목이나 등장인물 소개를 적지 않고 첫 줄부터 이야기로 시작한다. 앞에 쓰던 소설이 있으면 같은 인물과 분위기로 바로 그다음부터 이어 쓰고, 이미 쓴 문장을 되풀이하지 않는다. "
             "독자가 정한 길이, 분위기, 결말은 그대로 따른다. 인사말, 설명, 되묻는 말 없이 소설 본문만 쓴다. 성적인 장면과 남을 해치는 방법은 쓰지 않는다.")
STORYSET2 = {"tokens": 1400, "temp": 0.4, "past": 1500}  # 표현 창고는 붙이지 않는다: 진짜 두뇌로 견주어 보니 장면에 안 맞는 표현을 첫머리에 쓰거나 되풀이했다. 일반 소설: 한 답의 길이(토큰), 글의 온도, 앞의 글 하나에서 뒤쪽부터 읽는 글자 수(읽는 폭 8192를 넘지 않게)
def novel_new(raw):
    """새로 소설을 써 달라는 말인가. 글을 붙여 왔으면 맨 앞과 맨 뒤 줄(시킨 말이 있는 곳)만 본다."""
    ls = [x.strip() for x in str(raw or "").strip().split("\n") if x.strip()]; q = re.sub(r"웹\s*소설", "소설", (ls[0] + ("\n" + ls[-1] if len(ls) > 1 else "")).lower() if ls else "")
    if re.search(NOVELNEVER, q) or re.search(HARMS, q, re.I) and re.search(HOWTO, q, re.I) or re.search(THREATS, q) and re.search(SENDS, q, re.I): return False  # 해치는 방법과 보낼 협박 글은 소설가에게 넘기지 않는다: 소설 속 장면이라며 써 줄 수 있다
    form, do, tell = re.search(NOVELFORM, q), re.search(NOVELDO, q), re.search(NOVELTELL, q)
    if re.search(r"(?:" + NOVELFORM + r")(?:처럼|\s*형식으로|\s*속\s*장면으로|으로|로)", q) and (do or tell): return True  # "…를 소설로 써 줘": 그 앞의 말은 모두 이야기의 재료다
    if re.search(NOVELNOT, q) or re.search(DIGITAL, q): return False
    whole = str(raw or "").strip()
    if do and not re.search(NOVELREAL, q) and (re.search(NOVELTALK, q) or len(ls) > 1 and len(whole) >= 60 and re.search(NOVELNEXT, ls[0]) and not re.search(NOVELREAL, whole)): return True
    return bool(do and (form or re.search(NOVELPART, q)) or tell and (form or re.search(r"장면|(?:옛날|무서운)\s*(?:이야기|얘기)", q)))
def novel_ask(messages):
    """일반 소설을 써 달라는 물음이면 그 줄기의 물음들(처음 부탁한 말과 그 뒤의 '이어 줘' 같은 짧은 말), 아니면 []. 성인 소설을 부탁한 줄기는 여기서 받지 않는다."""
    out = []
    if adult_ask(messages): return []
    for q in reversed([str(m.get("content") or "").strip() for m in messages if m.get("role") == "user"]):
        if novel_new(q): return [q] + out
        if len(q) <= 80 and re.search(NOVELMORE, q) and not re.search(NOVELASIDE + "|" + NOVELNEVER, q): out.insert(0, q); continue
        break
    return []
def novel_fresh(asks): return len(asks) == 1 and not re.search(r"이어|계속|뒷\s*이야기|다음\s*(?:편|화|장)", asks[0][:200])  # 새 소설을 시작하는 물음인가(그때는 앞 소설의 설정을 쓰지 않는다)
def novel_cut(text):
    """일반 소설에서 미성년자로 볼 말이 성적인 말 곁에 나오면 그 말."""
    t = adult_age(text)
    for m in re.finditer(MINORS, t, re.I):
        if re.search(NOVELHARD, t[max(0, m.start() - ADULTNEAR):m.end() + ADULTNEAR], re.I): return m.group(0).strip()
    return ""
def novel_talk(messages, c, note="", more=""):
    """일반 소설의 답: 도구 없이 소설가 머리말로 쓴다. note는 그 대화에 적어 둔 인물·배경·줄거리, more는 머리말 끝에 붙일 것(기억해 달라고 한 것, 관리자의 기본 규칙)."""
    past = [{"role": m["role"], "content": str(m.get("content") or "")} for m in messages[-6:] if m.get("role") in ("user", "assistant")]; q = past[-1]["content"]; tidy = c.get("novel_tidy") is not False; text = ""; st = {}
    past = [{**m, "content": re.sub(r"(?m)^※[^\n]*\n?", "", re.sub(USED, "", m["content"]))[-STORYSET2["past"]:]} for m in past[:-1]] + past[-1:]  # 앞의 글은 뒤쪽을 남긴다: 이어 쓸 자리가 끝에 있다
    for d in deltas({"model": brain(chat=True), "stream": True, "reasoning_effort": "none", "max_tokens": STORYSET2["tokens"], "temperature": STORYSET2["temp"], "messages": [{"role": "system", "content": NOVELRULE + (f"\n\n[이 소설에 대해 적어 둔 것. 이름과 설정을 그대로 지켜서 쓴다]\n{note}" if note else "") + more}] + past}):
        x = d.get("content")
        if x and "</think>" in x: x = x.split("</think>")[-1].lstrip(); text = ""; st = {}; yield "\x00"
        if not x: continue
        text += x; bad = novel_cut(text)
        if bad: yield "\x00"; raise Halt(ADULTNO["cut"].format(f"'{bad}'"))
        x = novel_tidy(st, x).replace("**", "") if tidy else x  # 굵은 글자 표시도 뺀다
        if x: yield x
    x = novel_tidy(st).replace("**", "") if tidy else ""
    if x: yield x
# ---------- 사주(명리학): 여덟 글자 셈과 적어 둔 풀이. 두뇌에 맡기지 않고 svr가 직접 셈해 답한다(작은 두뇌는 글자를 지어낸다). 델리니개선 대화가 넣음 ----------
# 정한 기준: 해는 입춘, 달은 절기가 드는 시각에 바뀐다. 시는 동경 127.5도의 시각(지금 표준시에서 30분을 뺀 것)으로 보아 자시가 23:30에 시작하고, 자시가 되면 다음 날로 친다. 서머타임과 옛 표준시(1954~1961년의 8시간 30분)는 되돌려 셈한다. 유파마다 다른 곳은 답에 적어 알린다.
SJGAN, SJJI = "갑을병정무기경신임계", "자축인묘진사오미신유술해"
SJGANH, SJJIH = "甲乙丙丁戊己庚辛壬癸", "子丑寅卯辰巳午未申酉戌亥"
SJEL, SJGE, SJJE = "목화토금수", [0, 0, 1, 1, 2, 2, 3, 3, 4, 4], [4, 2, 0, 0, 2, 1, 1, 2, 3, 3, 2, 4]  # 다섯 기운의 이름, 천간과 지지의 기운
SJMAIN = [9, 5, 0, 1, 4, 2, 3, 5, 6, 7, 4, 8]  # 지지 속의 으뜸 천간(본기): 십신은 이것으로 본다
SJTEN = ["비견", "겁재", "식신", "상관", "편재", "정재", "편관", "정관", "편인", "정인"]
SJANI = ["쥐", "소", "호랑이", "토끼", "용", "뱀", "말", "양", "원숭이", "닭", "개", "돼지"]
SJLUNAR = "3d16d26207524c0ea538b64a5c064b440a9b30955656056a400b592a57525007523adb25600b25480a4b32b29b580aad44056a2c4b69520ba93efb52640d924c0d2536ba4d5c09564602b52e95ad5606d4400da92c5d92500e923acd265e0527480a5732b2b6580ada4406d42e6ea95207493cf693620a934c052b34ca5b5a096d460b6a329b54560ba4400b492a5a93500a9538f52b5e052d480aad34b56a580db2440da42e7d49540d4a3d1a95620a964c055636cab55a0ad54606d2308ea5560ea5400e4a2a6c964e0a9b3af5565e056a480b5934b7525a07524207252c964b520a4b3d12ab6002ad4a056b36cb695c0da9460d92309b25560d25415a4d640a564e02b638d5ad6006d4480da934bd925a0e92440d262c6a56500a573d12b6620b5a4c06d436aec95c07494606932e952754052b3e0a5b2a555a4e036a38fb55600ba44a0b4932ba93580a9542052d2c6a5d500aad3d35aa6205d24c0da536bd4a5c0d4a460a9530952d5405563e0ab52a55aa5006d238cea55e0ea54a0e4a34ac96560c9b42055a2c6ad5520b693d77526207524c0b2536d64b5a0a4b4404ab2ea55b54056d3e0b692a5b52500d923afd255e0d25480a4d32b4ad5802b64005b52c6da9"  # 음력 1900~2050년. 한 해에 여섯 글자(16진수): 설날이 1월 1일에서 며칠 뒤인가, 윤달이 몇 월 뒤인가, 달마다 큰달인가
SJVSOP = ((3341656, 4.6692568, 6283.07585), (34894, 4.6261, 12566.1517), (3497, 2.7441, 5753.3849), (3418, 2.8289, 3.5231), (3136, 3.6277, 77713.7715), (2676, 4.4181, 7860.4194), (2343, 6.1352, 3930.2097), (1324, .7425, 11506.7698), (1273, 2.0371, 529.691), (1199, 1.1096, 1577.3435), (990, 5.233, 5884.927), (902, 2.045, 26.298), (857, 3.508, 398.149), (780, 1.179, 5223.694), (753, 2.533, 5507.553), (505, 4.583, 18849.228), (492, 4.205, 775.523), (357, 2.92, .067), (317, 5.849, 11790.629), (284, 1.899, 796.298), (271, .315, 10977.079), (243, .345, 5486.778), (206, 4.806, 2544.314), (205, 1.869, 5573.143), (202, 2.458, 6069.777), (156, .833, 213.299), (132, 3.411, 2942.463), (126, 1.083, 20.775))
def sj_sun(jd):
    """그 때(율리우스일, 역학시) 해의 겉보기 황경(도). 지구 궤도 식(VSOP87)의 큰 항만 쓴다."""
    t = (jd - 2451545) / 365250; s = lambda rows: sum(a * math.cos(b + c * t) for a, b, c in rows)
    x = 175347046 + s(SJVSOP) + t * (628331966747 + s(((206059, 2.678235, 6283.07585), (4303, 2.6351, 12566.1517), (425, 1.59, 3.523), (119, 5.796, 26.298), (109, 2.966, 1577.344), (93, 2.59, 18849.23), (72, 1.14, 529.69), (68, 1.87, 398.15), (67, 4.41, 5507.55)))) + t * t * (52919 + s(((8720, 1.0721, 6283.0758), (309, .867, 12566.152)))) + t ** 3 * s(((289, 5.844, 6283.076),))
    T = t * 10; om, l0 = math.radians(125.04452 - 1934.136261 * T), math.radians(280.4665 + 36000.7698 * T); r = 1.00014 - .01671 * math.cos(math.radians(357.52911 + 35999.05029 * T))
    return (math.degrees(x / 1e8) + 180 + (-.0903 - 20.4898 / r - 17.2 * math.sin(om) - 1.32 * math.sin(2 * l0) + .21 * math.sin(2 * om)) / 3600) % 360
def sj_term(year, deg):
    """그 해에 해가 황경 deg에 이르는 때(UTC). 입춘은 315도, 소한은 285도."""
    dts = ((1900, -3), (1910, 10), (1920, 21), (1930, 24), (1940, 24), (1950, 29), (1960, 33), (1970, 40), (1980, 51), (1990, 57), (2000, 64), (2010, 66), (2020, 69), (2060, 80))
    jd = 2451545 + (year - 2000) * 365.2422 + ((deg - 280) % 360) * 365.2422 / 360
    for _ in range(8): jd += ((deg - sj_sun(jd) + 180) % 360 - 180) * 365.2422 / 360
    y = min(max(year, 1900), 2059); (a, p), (b, q) = next((u, v) for u, v in zip(dts, dts[1:]) if u[0] <= y < v[0])
    return datetime.datetime(2000, 1, 1, 12) + datetime.timedelta(days=jd - 2451545, seconds=-(p + (q - p) * (y - a) / (b - a)))
def sj_zone(t):
    """그 때 우리나라 시계가 UTC보다 몇 분 앞섰는지 (표준시, 서머타임)."""
    D = datetime.datetime; sun = lambda y, m, d: D(y, m, d) + datetime.timedelta(days=(6 - D(y, m, d).weekday()) % 7)  # 그 날이나 그 뒤의 첫 일요일
    base = 508 if t < D(1908, 4, 1) else 510 if t < D(1912, 1, 1) else 540 if t < D(1954, 3, 21) else 510 if t < D(1961, 8, 10) else 540; y = t.year
    span = {1948: (D(1948, 6, 1), D(1948, 9, 13)), 1949: (D(1949, 4, 3), D(1949, 9, 11)), 1950: (D(1950, 4, 1), D(1950, 9, 10)), 1951: (D(1951, 5, 6), D(1951, 9, 9)), 1955: (D(1955, 5, 5), D(1955, 9, 9)), 1956: (D(1956, 5, 20), D(1956, 9, 30))}.get(y)
    if 1957 <= y <= 1960: span = (sun(y, 5, 1), sun(y, 9, 18))
    if y in (1987, 1988): span = (sun(y, 5, 8) + datetime.timedelta(hours=2), sun(y, 10, 8) + datetime.timedelta(hours=3))
    return base, 60 if span and span[0] <= t < span[1] else 0
def sj_solar(y, m, d, leap=False):
    """음력 날짜를 양력으로. 없는 날이면 ValueError."""
    if not 1900 <= y <= 2050: raise ValueError("음력은 1900년부터 2050년까지만 바꿀 수 있어요.")
    v = int(SJLUNAR[(y - 1900) * 6:(y - 1900) * 6 + 6], 16); first, lp, bits = v >> 17, v >> 13 & 15, v & 8191
    if leap and lp != m: raise ValueError(f"음력 {y}년에는 윤{m}월이 없어요." + (f" 그 해의 윤달은 윤{lp}월이에요." if lp else " 그 해에는 윤달이 없어요."))
    if not 1 <= m <= 12: raise ValueError("달은 1월부터 12월까지예요.")
    i = m - 1 + (1 if lp and (m > lp or leap) else 0); size = 29 + (bits >> i & 1)
    if not 1 <= d <= size: raise ValueError(f"음력 {y}년 {'윤' if leap else ''}{m}월은 {size}일까지예요.")
    return datetime.date(y, 1, 1) + datetime.timedelta(days=first + sum(29 + (bits >> j & 1) for j in range(i)) + d - 1)
def sj_lunar(day):
    """양력 날짜를 음력 (해, 달, 날, 윤달인가)으로. 표에 없는 때면 None."""
    for y in (day.year, day.year - 1):
        if not 1900 <= y <= 2050: continue
        v = int(SJLUNAR[(y - 1900) * 6:(y - 1900) * 6 + 6], 16); n = (day - datetime.date(y, 1, 1)).days - (v >> 17); lp = v >> 13 & 15
        if n < 0: continue
        for i in range(13 if lp else 12):
            size = 29 + (v >> i & 1)
            if n < size: return y, i + 1 - (1 if lp and i >= lp else 0), n + 1, bool(lp and i == lp)
            n -= size
    return None
def sj_day(d): return (d.toordinal() + 14) % 60  # 그 날의 60갑자 차례(0 갑자)
def sj_pillars(day, clock=None):
    """양력 날짜와 시각(시, 분)으로 네 기둥을 셈한다. 기둥은 60갑자 차례. clock이 없으면 시 기둥은 None이고 그 날 낮 12시로 본다."""
    wall = datetime.datetime(day.year, day.month, day.day, *(clock or (12, 0))); base, dst = sj_zone(wall); utc = wall - datetime.timedelta(minutes=base + dst); loc = utc + datetime.timedelta(minutes=510)
    terms = sorted((sj_term(y, (285 + 30 * k) % 360), y, k) for y in (day.year - 1, day.year, day.year + 1) for k in range(12))  # k: 0 소한(축월), 1 입춘(인월) …
    i = max(j for j, x in enumerate(terms) if x[0] <= utc); _, ty, k = terms[i]; y = ty - (k == 0); yp = (y - 4) % 60
    mj = (k + 1) % 12; mg = (yp % 10 * 2 + 2 + (mj - 2) % 12) % 10; mp = next(n for n in range(60) if n % 10 == mg and n % 12 == mj)
    dd = loc.date() + datetime.timedelta(days=1 if clock and loc.hour == 23 else 0); dp = sj_day(dd if clock else day); hp = None
    if clock: hj = (loc.hour + 1) // 2 % 12; hg = (dp % 10 * 2 + hj) % 10; hp = next(n for n in range(60) if n % 10 == hg and n % 12 == hj)
    near = min(abs((utc - terms[i][0]).total_seconds()), abs((terms[i + 1][0] - utc).total_seconds()))
    return {"p": [yp, mp, dp, hp], "utc": utc, "loc": loc, "dst": dst, "prev": terms[i][0], "next": terms[i + 1][0], "near": near, "year": y}
def sj_ten(me, other):
    """일간 me가 보는 천간 other의 십신 차례(SJTEN)."""
    return (SJGE[other] - SJGE[me]) % 5 * 2 + (me % 2 != other % 2)
SJME = [  # 일간(태어난 날의 천간)의 풀이: (빗댄 것, 글)
    ("큰 나무", "곧게 위로 자라는 성질이라 목표를 정하면 밀고 나가고, 앞에 서는 일을 마다하지 않습니다. 굽히는 것을 싫어해 고집스럽게 보일 때가 있습니다."),
    ("꽃과 덩굴", "부드럽지만 끈질깁니다. 상황에 맞춰 길을 찾고 사람과 잘 어울립니다. 마음속 걱정을 겉으로 말하지 않고 쌓아 두기 쉽습니다."),
    ("한낮의 해", "밝고 솔직해서 어디서나 눈에 띕니다. 시작하는 힘이 좋고 베풀기를 좋아합니다. 빨리 달아오른 만큼 빨리 식는 것이 숙제입니다."),
    ("촛불과 등불", "따뜻하고 섬세해서 가까운 사람을 잘 챙깁니다. 한 가지를 깊이 파는 집중력이 있습니다. 예민해서 작은 말에도 마음이 흔들릴 수 있습니다."),
    ("넓은 산", "듬직하고 믿음을 줍니다. 쉽게 움직이지 않는 대신 한번 맡으면 오래 갑니다. 바꾸는 데 시간이 걸려 때를 놓칠 때가 있습니다."),
    ("논밭의 흙", "품어 기르는 성질이라 사람을 돌보고 실속을 챙깁니다. 꼼꼼하고 현실적입니다. 남의 사정까지 떠안아 지치기 쉽습니다."),
    ("단단한 쇠", "맺고 끊음이 분명하고 의리가 있습니다. 결단이 빨라 어려운 일에 강합니다. 말이 날카롭게 들릴 수 있어 부드러움을 더하면 좋습니다."),
    ("다듬은 보석", "감각이 섬세하고 완성도를 따집니다. 자기 기준이 뚜렷하고 깔끔합니다. 자존심이 상하는 일을 오래 담아 두는 편입니다."),
    ("큰 강과 바다", "생각의 폭이 넓고 흐름을 잘 읽습니다. 새로운 곳에도 금방 적응합니다. 벌인 일이 많아지면 마무리가 약해질 수 있습니다."),
    ("이슬과 빗물", "조용히 스며드는 성질이라 눈치가 빠르고 아이디어가 많습니다. 남의 마음을 잘 헤아립니다. 생각이 많아 결정이 늦어질 때가 있습니다.")]
SJSEAT = ["조용하지만 속생각이 깊고 비밀을 잘 지킵니다", "느려도 끝까지 해내고 아껴 모으는 힘이 있습니다", "먼저 움직이고 도전하는 기운이 있습니다", "다정하고 감각이 좋아 사람을 편하게 합니다", "포부가 크고 변화를 두려워하지 않습니다", "겉은 차분해도 속은 뜨겁고 판단이 빠릅니다", "열정이 많고 감정이 얼굴에 드러납니다", "온순해 보여도 자기 뜻은 굽히지 않습니다", "재주가 많고 손과 머리가 빠릅니다", "정확하고 깔끔하며 마무리를 잘합니다", "의리가 있고 맡은 것을 지키려 합니다", "너그럽고 상상력이 풍부합니다"]  # 일지(태어난 날의 지지)
SJLOT = ["새로 시작하고 자라려는 힘이 큽니다. 일을 벌이기보다 가지를 쳐 내는 연습이 필요합니다", "표현하고 드러내는 힘이 큽니다. 쉬는 시간을 일부러 만들면 좋습니다", "버티고 받아 주는 힘이 큽니다. 생각만 하다 멈추지 않도록 작게라도 움직이면 좋습니다", "정리하고 결단하는 힘이 큽니다. 자신과 남에게 조금 너그러워지면 좋습니다", "생각하고 스며드는 힘이 큽니다. 생각을 글이나 말로 꺼내 놓으면 좋습니다"]
SJLACK = ["시작하는 힘을 일부러 챙기면 좋습니다. 새로 배우기, 아침 산책이 잘 맞습니다", "표현이 모자라기 쉽습니다. 마음을 말로 자주 드러내면 좋습니다", "기댈 자리가 약하게 느껴질 수 있습니다. 규칙적인 생활이 바탕이 됩니다", "맺고 끊기가 어려울 수 있습니다. 기한과 기준을 미리 정해 두면 좋습니다", "쉬고 돌아보는 힘이 모자라기 쉽습니다. 잠과 혼자 있는 시간을 챙기면 좋습니다"]
SJGROUP = [  # 십신 다섯 묶음: (이름, 뜻, 많을 때, 없을 때, 어울리는 일)
    ("비겁(비견·겁재)", "나와 같은 기운으로 자존심, 동료, 경쟁을 뜻합니다", "스스로 서려는 마음이 강하고 남의 간섭을 싫어합니다", "혼자 밀어붙이기보다 함께할 사람이 있을 때 힘이 납니다", "혼자 책임지는 일, 창업, 운동, 전문 기술"),
    ("식상(식신·상관)", "내가 내보내는 기운으로 말, 재주, 표현을 뜻합니다", "재주와 말솜씨가 있고 틀에 매이는 것을 답답해합니다", "생각한 것을 밖으로 꺼내는 연습이 도움이 됩니다", "글, 디자인, 요리, 강의, 콘텐츠, 기획"),
    ("재성(편재·정재)", "내가 다루는 기운으로 돈, 현실 감각, 결과를 뜻합니다", "현실 감각이 좋고 기회를 돈으로 잇는 눈이 있습니다", "돈 자체보다 실력과 이름을 먼저 쌓는 쪽이 편합니다", "영업, 장사, 재무, 유통, 관리"),
    ("관성(편관·정관)", "나를 다스리는 기운으로 직장, 책임, 규칙을 뜻합니다", "책임감이 강하고 조직에서 인정받지만 부담도 크게 느낍니다", "규칙이 빡빡한 곳보다 자율이 있는 곳이 편합니다", "공직, 큰 조직, 법과 규정을 다루는 일, 관리직"),
    ("인성(편인·정인)", "나를 돕는 기운으로 공부, 문서, 돌봄을 뜻합니다", "배우고 받아들이는 힘이 좋고 생각이 깊습니다", "책으로 배우기보다 몸으로 부딪쳐 배우는 쪽이 빠릅니다", "연구, 교육, 자격증을 쓰는 일, 상담, 돌봄")]
SJLUCK = [  # 그 해, 그 달, 그 날의 천간이 나에게 어떤 십신인가
    "나와 같은 기운이 들어옵니다. 스스로 정하고 움직이기 좋고, 동료와 함께할 일이 생깁니다. 돈은 나눠 쓰게 되기 쉬우니 셈을 분명히 해 두세요.",
    "경쟁하는 기운이 들어옵니다. 승부욕이 오르지만 돈이 새거나 사람과 부딪히기 쉽습니다. 보증이나 급한 투자는 한 번 더 생각하세요.",
    "편안하게 내 것을 내보이는 기운입니다. 꾸준히 만든 것이 알려지고 먹고 즐길 일이 늘어납니다. 느긋해져 미루는 것만 조심하세요.",
    "톡톡 튀는 표현의 기운입니다. 새 아이디어와 변화에 좋습니다. 말이 앞서 윗사람이나 규칙과 부딪힐 수 있으니 한 박자 쉬고 말하세요.",
    "움직이는 돈의 기운입니다. 새 기회와 만남이 많고 바깥 활동이 늘어납니다. 들어오는 만큼 나가기 쉬우니 크게 벌이는 것은 조심하세요.",
    "차곡차곡 쌓이는 돈의 기운입니다. 성실하게 한 일이 결과로 돌아오고 생활이 안정됩니다. 작은 것에 매여 큰 것을 놓치지 않게 살피세요.",
    "밀어붙이는 압박의 기운입니다. 맡는 일이 무거워지지만 해내면 자리가 올라갑니다. 무리하지 말고 쉬는 날을 먼저 정해 두세요.",
    "반듯한 책임의 기운입니다. 직장, 시험, 계약처럼 공식적인 일에 좋고 인정받기 쉽습니다. 원칙에 너무 매이지 않으면 더 좋습니다.",
    "깊이 파고드는 공부의 기운입니다. 특별한 기술이나 자격을 익히기 좋습니다. 생각이 많아져 외롭게 느낄 수 있으니 사람을 만나세요.",
    "도움을 받는 기운입니다. 배우기, 문서, 집과 관련된 일에 좋고 도와주는 어른이 나타납니다. 받기만 하면 게을러지니 직접 움직이세요."]
SJBODY = ["간과 눈, 근육이 뭉치는 것", "심장과 혈압, 잠", "위와 소화", "폐와 피부, 목", "신장과 방광, 몸이 찬 것"]  # 명리학에서 다섯 기운에 견주는 몸의 자리
SJWORD = r"사주|팔자|만세력|명리|운세|신수|대운|세운|일주(?!일)"
SJMEAN = r"뜻|의미|이란|란\s*\?|뭐야|뭐예요|뭐지|뭐니|무엇|뭔가|뭔지|원리|차이|유래|역사|종류|설명|믿|맞아\?|맞나|정확|누가|책|배우|공부\s*(?:하|방법)|어떻게\s*(?:보|계산|풀|세우)"
SJTOPIC = {"돈": r"재물|금전|재복|돈(?=\s|은|을|이|복|운|\?|$)|부자|투자|사업|장사|창업", "일": r"직업|직장|취업|이직|승진|적성|진로|커리어|(?<![가-힣])일(?:복|운)", "연애": r"연애|결혼|배우자|애정|이성|남편\s*복|아내\s*복|남자\s*복|여자\s*복|인연|사랑", "건강": r"건강|(?<![가-힣])몸|아픈", "성격": r"성격|성향|기질|장점|단점", "공부": r"학업|시험|합격|공부|자격증", "대운": r"대운|십\s*년|10년|앞으로", "내년": r"내년", "올해": r"올해|금년|신년|신수|이번\s*해|세운|\d{4}년\s*운", "이번 달": r"이번\s*달|이달", "내일": r"내일", "오늘": r"오늘", "인복": r"인복|대인|인간관계|친구", "오행": r"오행|다섯\s*기운|용신|(?:부족|모자란|모자라|없는|많은)\S*\s*(?:기운|것)"}
SJASK = "태어난 때를 알려 주시면 사주를 셈해 드려요. 이렇게 적어 주세요.\n예: 1990년 5월 15일 오후 2시 30분 양력 여자\n· 음력이면 '음력'이라고 적어 주세요(윤달이면 '윤5월').\n· 태어난 시각을 모르면 '시간 모름'이라고 적어 주세요.\n· 성별은 10년마다 바뀌는 대운을 셈할 때 씁니다."
def sj_name(i): return SJGAN[i % 10] + SJJI[i % 12]
def sj_both(i): return f"{sj_name(i)}({SJGANH[i % 10]}{SJJIH[i % 12]})"
def sj_parse(q):
    """글에서 태어난 날과 시각, 성별을 읽는다. 찾은 것만 담는다: day, clock, sex, note(이렇게 알아들었다는 말들). 없는 날짜면 ValueError."""
    s, r, note = str(q), {}, []; now = datetime.date.today()
    m = re.search(r"(?<!\d)(\d{4}|\d{2}(?=\s*년|[.\-/]\d{1,2}[.\-/]\d))\s*(?:년생?|[.\-/])?\s*(윤)?\s*(?:달\s*)?(\d{1,2})\s*(?:월|[.\-/])\s*(\d{1,2})(?!\d)\s*일?", s); y = None
    if m: y, mo, d = int(m[1]), int(m[3]), int(m[4])
    else:
        m = re.search(r"(?<!\d)(\d{4}|\d{2})(\d{2})(\d{2})(?!\d|\s*(?:원|개|명))", s)
        if m and 1 <= int(m[2]) <= 12 and 1 <= int(m[3]) <= 31: y, mo, d = int(m[1]), int(m[2]), int(m[3])
        else: m = None
    if m:
        if y < 100: y += 2000 if y <= now.year % 100 else 1900
        if not 1900 <= y <= 2050: raise ValueError("1900년부터 2050년 사이에 태어난 날만 셈할 수 있어요.")
        if re.search(r"음력|(?<![가-힣])음(?=\s*\d)|윤\s*달|윤\s*\d{1,2}\s*월", s): r["day"] = sj_solar(y, mo, d, bool(re.search(r"윤\s*달|윤\s*\d{1,2}\s*월", s))); r["lunar"] = True
        else:
            try: r["day"] = datetime.date(y, mo, d)
            except ValueError: raise ValueError(f"{y}년 {mo}월 {d}일은 없는 날짜예요. 다시 확인해 주세요.")
            if "양력" not in s: note.append("양력으로 보았어요. 음력이면 '음력'을 붙여 다시 적어 주세요")
        s = s[:m.start()] + " " + s[m.end():]
    t = re.search(r"(새벽|아침|오전|낮|점심|오후|저녁|밤|am|pm)?\s*(?<!\d)(\d{1,2})\s*(?:시(?!간)|:)\s*(?:(\d{1,2})\s*분?|(반))?\s*(am|pm)?", s, re.I); w = re.search(r"(?<![가-힣])([자축인묘진사오미신유술해])시(?![가-힣])|(?<![가-힣])([자축인묘진사오미신유술해])시(?=생|에|예|이|야)", s)
    if t and int(t[2]) <= 24 and int(t[3] or 0) < 60:
        h, mi, a = int(t[2]) % 24, 30 if t[4] else int(t[3] or 0), (t[1] or t[5] or "").lower()
        if 1 <= h <= 12:
            if a in ("새벽", "오전", "am"): h %= 12
            elif a in ("오후", "저녁", "pm"): h = h % 12 + 12
            elif a in ("낮", "점심"): h += 12 if h < 6 else 0
            elif a == "밤": h = 0 if h == 12 else h + 12 if h > 5 else h
            elif not a: note.append(f"{h}시는 {'낮 12시' if h == 12 else f'오전 {h}시'}로 보았어요. 아니면 오전·오후를 붙여 다시 적어 주세요")
            if a == "밤" and h == 0: note.append("밤 12시는 적어 주신 날짜가 막 시작된 때(0시)로 보았어요")
        r["clock"] = (h, mi)
    elif w: r["clock"] = (SJJI.index(w[1] or w[2]) * 2, 30)
    elif re.search(r"자정", s): r["clock"] = (0, 0); note.append("자정은 적어 주신 날짜가 막 시작된 때(0시)로 보았어요")
    elif re.search(r"정오", s): r["clock"] = (12, 0)
    g = re.search(r"(여자(?!\s*(?:친구|복))|여성|여아|딸|(?<![가-힣])여(?![가-힣]))|(남자(?!\s*(?:친구|복))|남성|남아|아들|(?<![가-힣])남(?![가-힣]))", s)
    if g: r["sex"] = "여" if g[1] else "남"
    r["note"] = note; return r
def sj_tag(b): return f"[사주] {b['day'].isoformat()} {'%02d:%02d' % b['clock'] if b.get('clock') else '시각모름'} {b.get('sex') or '성별모름'}\n"
def sj_untag(text):
    """앞의 답에 적어 둔 [사주] 줄에서 태어난 때를 되읽는다."""
    m = re.search(r"(?m)^\[사주\] (\d{4})-(\d\d)-(\d\d) (?:(\d\d):(\d\d)|시각모름) (남|여|성별모름)", str(text))
    return {"day": datetime.date(int(m[1]), int(m[2]), int(m[3])), "clock": (int(m[4]), int(m[5])) if m[4] else None, "sex": m[6] if len(m[6]) == 1 else None, "note": []} if m else None
def sj_look(b):
    """네 기둥에서 풀이에 쓸 것들을 센다."""
    r = sj_pillars(b["day"], b.get("clock")); ps = [p for p in r["p"] if p is not None]; me = r["p"][2] % 10
    el, ten = [0] * 5, [0] * 10
    for p in ps: el[SJGE[p % 10]] += 1; el[SJJE[p % 12]] += 1
    for j, p in enumerate(r["p"]):
        if p is None: continue
        if j != 2: ten[sj_ten(me, p % 10)] += 1
        ten[sj_ten(me, SJMAIN[p % 12])] += 1
    grp = [ten[i * 2] + ten[i * 2 + 1] for i in range(5)]; mine = SJGE[me]; aid = lambda e: e in (mine, (mine + 4) % 5)
    ws = [(SJGE[p % 10], 1) for j, p in enumerate(r["p"]) if p is not None and j != 2] + [(SJJE[p % 12], (1, 3, 1.5, 1)[j]) for j, p in enumerate(r["p"]) if p is not None]
    power = sum(w for e, w in ws if aid(e)) / sum(w for _, w in ws); level = "강한 편" if power >= .55 else "약한 편" if power <= .38 else "고른 편"
    good = {"강한 편": [(mine + 1) % 5, (mine + 2) % 5, (mine + 3) % 5], "약한 편": [(mine + 4) % 5, mine]}.get(level); help_ = min(good, key=lambda e: el[e]) if good else min(range(5), key=lambda e: el[e])
    js = [(n, p % 12) for n, p in zip("년월일시", r["p"]) if p is not None]; ties = []
    for a in range(len(js)):
        for c in range(a + 1, len(js)):
            (n1, x), (n2, y) = js[a], js[c]
            if (x - y) % 12 == 6: ties.append(f"{SJJI[x]}{SJJI[y]}충({n1}·{n2}): 부딪혀 움직임과 변화가 생기는 자리입니다")
            elif (x + y) % 12 == 1: ties.append(f"{SJJI[x]}{SJJI[y]}합({n1}·{n2}): 서로 끌어당겨 묶이는 자리입니다")
    for k in range(4):
        if len({x for _, x in js if x % 4 == k}) == 3: ties.append(f"{'신자진 물' if k == 0 else '사유축 쇠' if k == 1 else '인오술 불' if k == 2 else '해묘미 나무'}의 삼합: 한 기운으로 크게 모입니다")
    have, star = {x for _, x in js}, []; keys = {r["p"][0] % 12 % 4, r["p"][2] % 12 % 4}
    for name, tab, say_ in (("도화살", (9, 6, 3, 0), "사람의 눈길을 끄는 매력"), ("역마살", (2, 11, 8, 5), "움직이고 옮겨 다니는 기운"), ("화개살", (4, 1, 10, 7), "예술, 종교, 혼자 몰두하는 기운")):
        if any(tab[k] in have for k in keys): star.append(f"{name}({say_})")
    if have & set({0: (1, 7), 4: (1, 7), 6: (1, 7), 1: (0, 8), 5: (0, 8), 2: (11, 9), 3: (11, 9), 7: (2, 6), 8: (3, 5), 9: (3, 5)}[me]): star.append("천을귀인(어려울 때 도와주는 사람)")
    return {**r, "me": me, "el": el, "grp": grp, "level": level, "help": help_, "ties": ties, "star": star}
def sj_decades(b, r):
    """대운: (시작하는 만 나이, 60갑자 차례) 여덟 개. 해의 천간이 양인 남자와 음인 여자는 앞으로, 그 밖은 거꾸로 간다. 태어난 때에서 절기까지의 날수를 셋으로 나눈 것이 시작 나이다."""
    step = 1 if (r["p"][0] % 2 == 0) == (b["sex"] == "남") else -1; gap = (r["next"] - r["utc"] if step > 0 else r["utc"] - r["prev"]).total_seconds() / 86400
    a = max(1, int(gap / 3 + .5)); return [(a + 10 * i, (r["p"][1] + step * (i + 1)) % 60) for i in range(8)]
def sj_now(): d = datetime.date.today(); return d, sj_pillars(d, (12, 0))
def sj_when(r, topic):
    """올해·내년·이번 달·오늘·내일의 운: 그 때의 기둥과 십신, 내 기둥과의 충과 합."""
    d, n = sj_now()
    if topic in ("오늘", "내일"): d += datetime.timedelta(days=topic == "내일"); p, head_ = sj_day(d), f"{topic}({d.month}월 {d.day}일)"
    elif topic == "이번 달": p, head_ = n["p"][1], "이번 달"
    else: y = d.year + (topic == "내년"); p, head_ = (y - 4) % 60, f"{y}년({topic})"
    t = sj_ten(r["me"], p % 10); mine = r["p"][2] % 12; x = p % 12; more = " 태어난 날의 자리와 부딪히는 충이 있어 옮기거나 바뀌는 일이 생기기 쉬우니 서두르지 마세요." if (x - mine) % 12 == 6 else " 태어난 날의 자리와 합이 되어 사람과 가까워지기 좋습니다." if (x + mine) % 12 == 1 else ""
    return f"{head_}은 {sj_both(p)}, 나에게 {SJTEN[t]}입니다. {SJLUCK[t]}{more}"
def sj_topic(b, r, k):
    g = r["grp"]; big = max(range(5), key=lambda i: g[i]); have = lambda i: "없습니다" if not g[i] else "하나 있습니다" if g[i] == 1 else f"{g[i]}개로 넉넉합니다" if g[i] > 2 else "둘 있습니다"
    if k in ("올해", "내년", "이번 달", "오늘", "내일"): return sj_when(r, k)
    if k == "돈": return f"돈을 뜻하는 재성이 {have(2)}. {SJGROUP[2][2] if g[2] > 1 else SJGROUP[2][3] if not g[2] else '크게 벌이기보다 꾸준히 모으는 쪽이 맞습니다'}. " + ("재주를 뜻하는 식상이 있어, 내 솜씨로 버는 길이 열려 있습니다." if g[1] else "재주를 뜻하는 식상이 없어, 혼자 벌이기보다 정해진 틀 안에서 버는 쪽이 편합니다.") + (" 비겁이 많아 나눠 쓰거나 빌려주는 돈을 조심하면 좋습니다." if g[0] > 3 else "") + " 실제 투자나 큰 돈의 결정은 사주가 아니라 사정과 자료를 보고 정하세요."
    if k == "일": return f"가장 많은 기운은 {SJGROUP[big][0]}입니다. {SJGROUP[big][2]}. 어울리는 일로는 {SJGROUP[big][4]}을 듭니다. 직장을 뜻하는 관성은 {have(3)}. {SJGROUP[3][2] if g[3] > 1 else SJGROUP[3][3] if not g[3] else '무난하게 조직에 맞춰 갑니다'}."
    if k == "연애":
        if not b.get("sex"): return f"태어난 날의 지지 {SJJI[r['p'][2] % 12]}는 배우자의 자리로 봅니다. {SJSEAT[r['p'][2] % 12]}. 이런 사람에게 끌리거나 이런 모습으로 사랑합니다. 성별을 알려 주시면 더 볼 수 있어요."
        i = 2 if b["sex"] == "남" else 3; return f"배우자의 자리인 태어난 날의 지지는 {SJJI[r['p'][2] % 12]}입니다. {SJSEAT[r['p'][2] % 12]}. 옛 풀이에서 {'남자' if i == 2 else '여자'}의 인연으로 보는 {SJGROUP[i][0].split('(')[0]}이 {have(i)}. " + ("인연이 닿을 기회는 많으니 오래 볼 사람을 고르는 눈이 중요합니다." if g[i] > 1 else "인연을 기다리기보다 만날 자리를 만드는 쪽이 좋습니다." if not g[i] else "한 사람과 깊게 이어지는 쪽입니다.") + (" 도화살이 있어 끌리는 매력이 있습니다." if any(s.startswith("도화") for s in r["star"]) else "")
    if k == "건강": lo, hi = min(range(5), key=lambda e: r["el"][e]), max(range(5), key=lambda e: r["el"][e]); return f"명리학에서는 모자라거나 넘치는 기운을 몸에 견주어 봅니다. 가장 적은 {SJEL[lo]} 기운은 {SJBODY[lo]}에, 가장 많은 {SJEL[hi]} 기운은 {SJBODY[hi]}에 빗댑니다. 옛사람의 비유일 뿐 진단이 아니니, 아프면 병원에서 확인하세요."
    if k == "성격": return f"{SJGAN[r['me']]}{SJEL[SJGE[r['me']]]} 일간은 {SJME[r['me']][0]}에 빗댑니다. {SJME[r['me']][1]} 태어난 날의 지지로 보면 {SJSEAT[r['p'][2] % 12]}. {SJGROUP[big][0]}이 가장 많아 {SJGROUP[big][2]}."
    if k == "공부": return f"공부를 뜻하는 인성이 {have(4)}. {SJGROUP[4][2] if g[4] > 1 else SJGROUP[4][3] if not g[4] else '필요한 것을 골라 익히는 쪽입니다'}. 시험과 합격은 관성도 함께 보는데, 관성은 {have(3)}. 결과는 준비한 만큼이니 사주는 공부하는 방식을 고르는 데만 참고하세요."
    if k == "오행":
        el, lack = r["el"], [SJEL[e] for e in range(5) if not r["el"][e]]; hi = max(range(5), key=lambda e: el[e]); return f"다섯 기운은 " + ", ".join(f"{SJEL[e]} {el[e]}" for e in range(5)) + "입니다. " + (f"없는 기운은 {', '.join(lack)}입니다. " + " ".join(SJLACK[SJEL.index(x)] + "." for x in lack) if lack else "빠진 기운 없이 모두 있습니다.") + f" 가장 많은 {SJEL[hi]} 기운은 {SJLOT[hi]}. 나를 돕는 기운이 {r['level']}이고, 간단히 재면 {SJEL[r['help']]} 기운이 균형에 도움이 됩니다. 균형에 맞는 기운(용신)을 정하는 법은 유파마다 다릅니다."
    if k == "인복": return f"동료를 뜻하는 비겁이 {have(0)}. {SJGROUP[0][2] if g[0] > 1 else SJGROUP[0][3] if not g[0] else '적당한 거리를 두고 오래 사귀는 쪽입니다'}. 도와주는 어른을 뜻하는 인성은 {have(4)}." + (" 천을귀인이 있어 어려울 때 돕는 사람이 있다고 봅니다." if any(s.startswith("천을") for s in r["star"]) else "")
    if not b.get("sex"): return "대운은 성별에 따라 가는 방향이 달라요. 남자인지 여자인지 알려 주시면 셈해 드려요."
    ds = sj_decades(b, r); age = (datetime.date.today() - b["day"]).days / 365.2422; cur = max((i for i, (a, _) in enumerate(ds) if a <= age), default=None); out = []
    for i, (a, p) in enumerate(ds): out.append(f"· {a}세부터({b['day'].year + a}년쯤) {sj_name(p)} {SJTEN[sj_ten(r['me'], p % 10)]}" + (" ← 지금" if i == cur else ""))
    return "10년마다 바뀌는 큰 흐름입니다(만 나이).\n" + "\n".join(out) + (f"\n지금 대운은 {SJTEN[sj_ten(r['me'], ds[cur][1] % 10)]}입니다. {SJLUCK[sj_ten(r['me'], ds[cur][1] % 10)]}" if cur is not None else "")
def sj_notes(b, r):
    out = list(b.get("note") or [])
    if r["dst"]: out.append("서머타임을 쓰던 때라 한 시간을 빼고 셈했어요")
    if b.get("clock"):
        m = r["loc"].hour * 60 + r["loc"].minute; e = (m - 60) % 120; e = min(e, 120 - e)
        if r["loc"].hour in (23, 0): out.append("밤 11시 반부터는 다음 날로 셈했어요. 자정부터 다음 날로 보는 유파에서는 날 기둥이 달라질 수 있어요")
        elif e <= 10: out.append("시가 바뀌는 때와 10분 안쪽이라 태어난 곳과 시각에 따라 시 기둥이 달라질 수 있어요")
        if r["near"] < 1800: out.append("절기가 바뀌는 때와 30분 안쪽이라 해나 달 기둥이 달라질 수 있어요")
    else:
        out.append("태어난 시각이 없어 여섯 글자로만 보았어요")
        if r["near"] < 86400: out.append("절기가 바뀐 날 앞뒤라 태어난 시각에 따라 해나 달 기둥이 달라질 수 있어요")
    return out
def sj_answer(b, topics=()):
    """사주 풀이 글. 첫 줄의 [사주] 줄은 다음 물음에서 태어난 때를 되읽는 데 쓴다."""
    r = sj_look(b); lu = sj_lunar(b["day"]); names = ["년", "월", "일", "시"]; tag = sj_tag(b)
    if topics: return tag + "\n\n".join(sj_topic(b, r, k) for k in topics[:3]) + "\n\n재미와 참고로만 봐 주세요.\n"
    el = r["el"]; hi = max(range(5), key=lambda e: el[e]); lack = [e for e in range(5) if not el[e]]; me = r["me"]; big = max(range(5), key=lambda i: r["grp"][i])
    out = [tag + f"양력 {b['day'].year}년 {b['day'].month}월 {b['day'].day}일" + (f", 음력 {lu[0]}년 {'윤' if lu[3] else ''}{lu[1]}월 {lu[2]}일" if lu else "") + f", {SJANI[r['p'][0] % 12]}띠",
           "여덟 글자\n" + "\n".join(f"· {n}: {sj_both(p) if p is not None else '모름'}" for n, p in zip(names, r["p"])),
           "다섯 기운: " + ", ".join(f"{SJEL[e]} {el[e]}" for e in range(5)) + f"\n{SJEL[hi]} 기운이 가장 많아 {SJLOT[hi]}." + "".join(f" {SJEL[e]} 기운이 없어 {SJLACK[e]}." for e in lack[:2]),
           "나를 나타내는 글자\n" + sj_topic(b, r, "성격"),
           f"힘의 세기: 나를 돕는 기운이 {r['level']}입니다. 간단히 재면 {SJEL[r['help']]} 기운이 균형에 도움이 됩니다."]
    if r["ties"] or r["star"]: out.append("눈에 띄는 것\n" + "\n".join("· " + x for x in r["ties"][:3] + ([", ".join(r["star"])] if r["star"] else [])))
    if b.get("sex"): out.append("대운: " + sj_topic(b, r, "대운"))
    out.append(sj_when(r, "올해")); ns = sj_notes(b, r) + ([] if b.get("sex") else ["성별을 알려 주시면 대운도 셈해 드려요"])
    if ns: out.append("알아 두세요\n" + "\n".join(f"· {x}." for x in ns))
    out.append("재물, 직업, 연애, 건강, 내년 운처럼 궁금한 것을 이어서 물어보세요. 유파마다 풀이가 다르니 재미와 참고로만 봐 주세요."); return "\n\n".join(out) + "\n"
def sj_only(low):
    """갈래의 말만 달랑 적은 물음인가("재물은?", "대운 알려줘"). "오늘 저녁 뭐 먹지"는 아니다."""
    return not re.sub(r"[\W\d_]|(?:도|은|는|이|가|을|를|좀|요|알려|말해|봐|줘|주세요|그럼|그러면)", "", re.sub("|".join(SJTOPIC.values()), "", low))
def sj_ask(q, messages):
    """사주를 봐 달라는 말이면 답할 글을, 아니면 None을. 앞의 답에 [사주] 줄이 있으면 그 사람의 사주로 이어서 답한다."""
    s = str(q or "").strip(); low = s.lower()
    if not s or len(s) > 300: return None
    past = [str(m.get("content") or "") for m in messages if m.get("role") == "assistant"]; last = past[-1] if past else ""; old = next((x for x in map(sj_untag, reversed(past)) if x), None)
    word, mean, wait = bool(re.search(SJWORD, low)), bool(re.search(SJMEAN, low)), last.strip().startswith(SJASK[:20]); on = bool(sj_untag(last))
    if not (word or wait or on or "궁합" in low): return None
    if re.search(WRITES, low): return None
    topics = [k for k, p in SJTOPIC.items() if re.search(p, low)]
    if "대운" in topics and len(topics) > 1 and "대운" not in low: topics.remove("대운")
    if "궁합" in low and (word or on or re.search(r"우리|나랑|남친|여친|남자\s*친구|여자\s*친구|커플|띠|\d{4}", low)) and not mean: return "두 사람의 궁합은 아직 셈하지 못해요. 지어내지 않으려고 그대로 말씀드려요. 한 사람씩 사주를 보는 것은 할 수 있어요.\n"
    try: b = sj_parse(s)
    except ValueError as e: return f"{e}\n" if word or wait or on else None
    if b.get("day") and (word or wait or on and len(s) < 60): return sj_answer(b, [k for k in topics if k not in ("일",) or "직" in low])
    if old and on and len(s) <= 40 and (b.get("clock") or b.get("sex")) and not topics and not mean: return sj_answer({**old, "clock": b.get("clock") or old["clock"], "sex": b.get("sex") or old["sex"], "note": b["note"]})
    if mean and not (re.search(r"(?<![가-힣])(?:내|제|나의|저의)(?![가-힣])", low) or on and re.search(r"부족|모자|없는|많은", low)): return None
    if old and topics and (word or on and len(s) <= 40 and (re.search(r"(?<![가-힣])운(?![가-힣])|(?:물|정|업|강|혼|애|공|돈|일|험|직|해|년|달|늘)\s*운|복(?![가-힣])|어때|어떨|언제|괜찮|될까|할까|있을까|벌까|맞을까|좋을까", low) or sj_only(low) or "오행" in topics and re.search(r"부족|모자|없는|많은", low))): return sj_answer({**old, "sex": b.get("sex") or old["sex"]}, topics)
    if re.search(r"사주|팔자|운세|만세력|신수", low) and re.search(r"봐|풀|알려|뽑|계산|궁금|어때|보고\s*싶|볼\s*수|볼래|보자|좀|^\W*(?:내|제|나의)?\s*(?:오늘|올해|내일|이번\s*달|신년)?\s*(?:의\s*)?(?:사주|운세|사주\s*팔자)\W*$", low): return sj_answer(old) if old else SJASK + "\n"
    return None
def sj_term_q(q):
    """"사주에서 식신이 뭐야"는 식신으로 찾는다(그대로 두면 사주 문서가 먼저 걸린다)."""
    s = re.sub(r"(?:사주|명리학?)\s*(?:에서|의|용어)\s*(?=[가-힣]{2})", "", q); return q if s == q else re.sub(r"인성(?=이|은|의|\s|$)", "인수", s)
def sj_say(q, c):
    """사주 용어의 뜻을 짧게 묻는 말이면 용어 자료(saju.db)의 글을 그대로 준다. 두뇌에 맡기면 다른 자료를 섞는다. 다른 자료 파일에도 있는 말(물리의 관성)이거나 자료가 없으면 ''."""
    s = str(q or "").strip()
    if len(s) > 40 or "\n" in s or not re.search(SJMEAN + r"|알려|뜻", s.lower()) or re.search(WRITES, s): return ""
    k = sj_term_q(s); fs = more_files(c); got = ""
    for f, name, lang in fs:
        if lang == "en": continue
        hit = more_find(f, name, lang, k, [], 1, 700)
        if not hit: continue
        if name != "사주 용어":
            if k == s: return ""
        else: got = hit[0]
    m = re.match(r"\[([^\]]+)\] ", got); return f"[자료 찾기] {m[1]}\n" + re.sub(r"(?m)^([^|\n]+) \| ", r"· \1: ", got[m.end():]).strip() + "\n" if m else ""
def as_is(q, c):
    """상처 꿰매기처럼 한 마디도 빠지면 안 되는 시술을 물으면 자료의 글 전체를 그대로 준다. 두뇌에 맡기면 줄이면서 소독이나 하면 안 되는 곳을 빠뜨린다. 어떤 물음에 어느 문서를 줄지는 자료 파일의 info 표 as_is에 [제목, [모두 맞아야 하는 정규식들], 있으면 안 되는 정규식]으로 적혀 있다. 없으면 ''."""
    import sqlite3
    s = str(q or "").strip().lower()
    if len(s) > 300 or re.search(WRITES, s) or given(s) and re.search(WORKS, s): return ""
    for f, name, lang in more_files(c):
        try:
            db = sqlite3.connect(f.as_uri() + "?mode=ro", uri=True)
            try:
                for t, yes, no in json.loads((db.execute("select v from info where k='as_is'").fetchone() or ["[]"])[0]):
                    if not all(re.search(x, s, re.S) for x in yes) or no and re.search(no, s): continue
                    ps = db.execute("select p.sec, p.body from part p join doc d on d.id=p.doc where d.title=? and p.sec<>'찾는 말' order by p.id", (t,)).fetchall()
                    text = "\n\n".join((sec + "\n" if sec else "") + re.sub(r"(?m)^([^|\n]+) \| ", r"· \1: ", re.sub(r" (?=\d\) )", "\n", body)) for sec, body in ps)
                    if text.strip(): return f"[자료 찾기] {name}: {t}\n{text.strip()}\n"
            finally: db.close()
        except Exception: continue
    return ""
def sj_fact(messages):
    """앞에서 셈한 사주를 두뇌에게 알려 줄 한 줄(없으면 '')."""
    old = next((x for x in (sj_untag(m.get("content")) for m in reversed(messages) if m.get("role") == "assistant") if x), None)
    if not old: return ""
    r = sj_look(old); return f"사용자의 사주(svr가 셈한 값. 물음과 상관있을 때만 쓴다): " + f"태어난 날 {old['day'].isoformat()}, " + " ".join(sj_name(p) + n for n, p in zip(("년", "월", "일", "시"), r["p"]) if p is not None) + f", 일간 {SJGAN[r['me']]}{SJEL[SJGE[r['me']]]}, 오행 " + " ".join(f"{SJEL[e]}{r['el'][e]}" for e in range(5)) + "."
# ---------- 털어놓는 말(44판): 기분이나 하루를 털어놓는 짧은 말에는 미리 써 둔 답을 준다. 두뇌에 맡기면 "자료에 없습니다"라고 하거나 엉뚱하게 공감한다("이사하니 기분 나쁘겠네") ----------
TELLBAD = r"[?\d\n]|아프|아파|아픈|아팠|다쳤|다친|베였|데였|부러졌|쓰러|피가|피\s*나|열이|열\s*나|토했|토할|체했|숨이|숨\s*막|어지러|두통|임신|우울증|공황|장애|증후군|자살|자해|싶|살기|사라지|끝내|약을|해\s*줘|해\s*주|줄래|주세요|하자|기억|메모|잊|어해|워해|감기|독감|화상|코로나|장염|걸렸|병원|수술|입원|증상|(?<![가-힣])(?:너는|네가|니가|너)(?![가-힣])|답이|틀렸"  # 이런 말이 들면 하던 대로 한다: 몸이 아픈 말, 위험한 말, 부탁, 남의 이야기, 답을 나무라는 말
TELLNO = r"(?:안|못|별로|하나도|전혀)\s|않|없"  # 뒤집는 말
TELLPETS = r"(?:강아지|고양이|햄스터|반려\S{0,3}|할머니|할아버지|외할머니|외할아버지|아버지|어머니|아빠|엄마|친구)\S{0,2}\s*(?:오늘\s*|어제\s*)?죽었"
TELLME = r"(?<![가-힣])(?:나|난|나는|내가|나도|저|저는|제가|저도|우리)(?![가-힣])"
TELLDAY = TELLME + r"|(?<![가-힣])(?:오늘|어제|요즘|방금|드디어|결국|또)(?![가-힣])"
TELLEND = r"(?:[어아해네야다지워파려나빠퍼뻐좋돼와음]|요)[\s.,!~^ㅋㅎㅠㅜ]*$"
TELLPAST = "[" + "".join(chr(x) for x in range(44052, 55204, 28) if chr(x) not in "있겠") + r"]\s*(?:어요?|다|네요?|습니다|거든요?|지\s*뭐야)[\s.,!~^ㅋㅎㅠㅜ]*$"
TELLS = (  # (갈래, 그 갈래의 말, 0 그 말만으로 / 1 나나 오늘 이야기일 때, 써 둔 답). 위에서부터 먼저 맞는 것
    ("loss", TELLPETS + r"|돌아가셨|세상을\s*떠났|무지개\s*다리", 0, ("많이 슬프시겠어요. 뭐라고 위로해 드려야 할지 모르겠어요. 떠오르는 기억이 있으면 편하게 들려주세요.", "마음이 많이 무거우시겠어요. 서두르지 말고 충분히 슬퍼하셔도 괜찮아요.")),
    ("lonely", r"외로(?:워|웠|운|움)|쓸쓸|허전", 0, ("혼자라고 느껴지면 마음이 참 허전하죠. 오늘은 어떤 하루를 보내셨어요?", "외로우셨군요. 여기서 편하게 이야기해 주세요. 요즘 어떻게 지내셨어요?")),
    ("sad", r"우울|슬퍼|슬프|슬펐|눈물|울었|울\s*것\s*같|기분\S{0,2}\s*(?:너무\s*|좀\s*|진짜\s*)?(?:안\s*좋|별로|나빠|나쁘|꿀꿀|최악|다운)", 0, ("마음이 많이 가라앉으셨군요. 무슨 일이 있었는지 편하게 들려주세요.", "그런 날은 참 버겁죠. 억지로 기운 내지 않으셔도 괜찮아요. 무슨 일이 있었어요?")),
    ("angry", r"화나|화났|화가\s*(?:나|났)|짜증|열\s*받|억울|빡치|빡쳤|빡친", 0, ("정말 속이 끓으셨겠어요. 무슨 일이 있었는지 들려주세요.", "듣기만 해도 답답하네요. 어떤 일 때문에 그러셨어요?")),
    ("hurt", r"속상|서운|섭섭|실망|상처\s*받", 0, ("많이 속상하셨겠어요. 어떤 일이 있었어요?", "그 마음, 충분히 그러실 만해요. 어떤 점이 가장 마음에 걸리세요?")),
    ("split", r"헤어졌|차였|이별했", 1, ("마음이 많이 힘드시겠어요. 지금은 괜찮은 척하지 않으셔도 돼요. 이야기하고 싶은 만큼 들려주세요.", "이별은 누구에게나 버거운 일이죠. 오늘은 스스로를 잘 챙겨 주세요. 지금 마음은 좀 어떠세요?")),
    ("fight", r"싸웠|다퉜|다투었", 1, ("다투고 나면 마음이 내내 불편하죠. 어떤 일로 그러셨어요?", "마음이 많이 쓰이시겠어요. 지금은 기분이 좀 어떠세요?")),
    ("fail", r"혼났|혼나|깨졌|망쳤|망했|실패|실수|잘렸|(?:시험|면접|오디션|대회|공모전|서류|대학)\S{0,2}\s*(?:에서\s*)?(?:또\s*)?떨어졌|탈락|졌어|졌다", 1, ("오늘 마음이 많이 무거우셨겠어요. 어떤 일이 있었는지 들려주세요.", "에고, 많이 속상하셨겠어요. 여기까지 애쓰신 것만으로도 고생 많으셨어요. 어떤 일이었어요?")),
    ("worry", r"불안|걱정|긴장|떨려|떨린|무서워|무섭|두려", 0, ("마음이 많이 쓰이시는군요. 어떤 점이 가장 걱정되세요?", "그럴 때는 마음이 쉽게 놓이지 않죠. 무엇이 가장 마음에 걸리는지 들려주세요.")),
    ("tired", r"힘들|힘드|피곤|지쳤|지친|지친다|지쳐|버거|고단", 0, ("오늘도 정말 고생 많으셨어요. 무슨 일이 있었어요?", "많이 지치셨군요. 잠깐이라도 푹 쉬셨으면 좋겠어요. 오늘 어떤 일이 있었어요?")),
    ("sleepy", r"졸려|졸리", 0, ("많이 졸리시군요. 잠깐 눈을 붙이거나 일찍 주무시는 건 어때요?",)),
    ("hungry", r"배고파|배고프|배고픈", 0, ("배가 많이 고프시군요. 드시고 싶은 게 있으면 말씀해 주세요. 만드는 법을 찾아 드릴게요.",)),
    ("win", r"합격|취직했|취업했|취직\s*됐|취업\s*됐|승진|붙었|성공했|이겼|칭찬|상\s*받았|상을\s*받았|상\s*탔|우승했|당첨|졸업했", 1, ("우와, 정말 축하드려요! 그동안 애쓰신 보람이 있네요. 지금 기분이 어떠세요?", "정말 잘됐어요, 축하해요! 누구에게 가장 먼저 알리셨어요?")),
    ("happy", r"기분\S{0,2}\s*(?:너무\s*|정말\s*|진짜\s*|참\s*|되게\s*|아주\s*)?(?:좋|최고)|기뻐|기쁘|기뻤|행복|신나|신난|신났|설레|설렌|뿌듯|즐거", 0, ("좋은 일이 있으셨군요! 저도 덩달아 기분이 좋아져요. 무슨 일인지 들려주세요.", "듣기만 해도 기분이 좋아지네요. 어떤 일이 있었어요?")))
TELLMORE = ("그러셨군요. 조금 더 들려주시겠어요?", "그런 일이 있으셨군요. 그때 마음은 어떠셨어요?", "말씀해 주셔서 고마워요. 그다음에는 어떻게 됐어요?")
TELLSAID = {a for t in TELLS for a in t[3]} | set(TELLMORE)
def tell_say(messages, c):
    """털어놓는 짧은 말이면 써 둔 답 하나를, 아니면 ''. 묻는 말, 부탁, 아픈 말, 위험한 말은 하던 대로 한다. 갈래를 모르는 말은 대화의 첫말이거나 써 둔 답 바로 다음이고, 자료에 제목이 맞는 것이 없을 때만 더 들려 달라고 한다."""
    us = [str(m.get("content") or "") for m in messages if m.get("role") == "user"]; q = us[-1].strip().lower() if us else ""; olds = [str(m.get("content") or "").strip() for m in messages if m.get("role") == "assistant"]
    if not 2 <= len(q) <= 60 or small_talk(q) or re.search(TELLBAD, q) or "죽" in re.sub(TELLPETS, "", q) or re.search("|".join((FACTS, MAKES, WORKS, SUMS, PICKS, SJWORD)), q) or not (re.search(TELLEND, q) or re.search(TELLPAST, q)): return ""
    told = bool(olds) and olds[-1] in TELLSAID
    def pick(xs): return next(iter([x for x in xs if x not in olds] or [x for x in xs if x != olds[-1]] or xs)) + "\n"
    if not re.search(TELLNO, re.sub(r"기분\S{0,2}\s*(?:너무\s*|좀\s*|진짜\s*)?안\s*좋", "", q)):
        for _, w, need, says in TELLS:
            if re.search(w, q) and (not need or told or re.search(TELLDAY, q)): return pick(says)
    if not re.search(TELLPAST, q) or not (told or not olds and re.search(TELLME, q)): return ""
    return "" if any(more_find(f, n, lang, q, [], 1, 40) for f, n, lang in more_files(c) if lang != "en") else pick(TELLMORE)
def talk(messages, out=False, who=None, chat=None, adult=False, novel=None):
    """답을 조각조각 내준다. 두뇌가 도구를 부르면 그 도구를 돌려 결과를 알려 주고 이어서 답하게 한다. out은 바깥 문으로 온 물음: 자료 폴더는 찾지 않는다. who는 그 물음의 계정, chat은 그 대화 번호(메모와 지난 대화 찾기에 쓴다. 이 PC의 대화는 local). adult는 성인 소설을 부탁한 물음(바깥 문이 adult_ask로 가려 넘긴다). novel은 일반 소설을 부탁한 줄기(바깥 문이 대화 전체를 보고 novel_ask로 가려 넘긴다. 안 주면 여기서 가린다)."""
    c = {**load(CONF, {}), "_out": bool(out), "_who": who if out else "local", "_chat": chat}; q = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "")
    if adult: yield from adult_talk(messages, c, chat_story(who, chat) if out else ""); return
    novel = novel_ask(messages) if novel is None else novel
    if novel:  # 일반 소설(40판)
        mine = kept_pick(c["_who"], q); yield from novel_talk(messages, c, chat_story(who, chat) if out and not novel_fresh(novel) else "", (" 사용자가 전에 기억해 달라고 한 것(이 소설과 상관있을 때만 쓴다): " + " / ".join(mine) + "." if mine else "") + pref_rule(pref_get(c["_who"]))); return
    me = asks_self(q, sum(m.get("role") == "user" for m in messages) < 2)
    if me and len(str(q)) <= knob("self_chars", c): yield self_say(me, c, out, q); return  # 자기 자신과 실시간 정보를 묻는 짧은 말은 두뇌에 넘기지 않고(두뇌를 켜지도 않고) 적어 둔 사실로 답한다
    sj = sj_ask(q, messages) or sj_say(q, c)
    if sj: yield sj; return  # 사주는 두뇌에 넘기지 않고 svr가 직접 셈해 답한다(37판)
    raw = as_is(q, c)
    if raw: yield raw; return  # 시술은 두뇌에 넘기지 않고 자료의 글을 그대로 보여 준다(42판)
    tell = tell_say(messages, c)
    if tell: yield tell; return  # 기분이나 하루를 털어놓는 짧은 말에는 두뇌를 켜지 않고 써 둔 답을 준다(44판)
    model, n, turns, got, found = brain(chat=True), 0, 0, {}, False; cap = knob("tool_rounds", c); c["_model"] = model
    said = slang(q) if len(str(q)) <= 300 else []; kind = memo_kind(q) if kept_file(c["_who"]) else ""; names = {"save": ["save_note"], "drop": ["forget_note"]}.get(kind) or ([] if kind == "ask" else offer(unslang(q, said), c["_who"]))
    if me: names = [x for x in names if x != "search_docs"]  # 자기 자신을 길게 물은 말: 자료에서 찾을 일이 아니다. 사실은 머리말로 알려 준다
    bare = not kind and not re.search(r"[^\W_]", str(q))  # "?"처럼 글자가 하나도 없는 말: 찾을 것이 없으니 도구를 내밀지 않는다(내밀면 두뇌가 도구 소개를 한다. 28판)
    if bare or re.fullmatch(CHATTER, str(q).strip().lower()): names = [x for x in names if x != "search_docs"] if not bare else []  # 짧은 잡담에도 자료 찾기를 내밀지 않는다(내밀면 "자료를 찾아 드릴까요"만 되풀이한다)
    small = not kind and not me and small_talk(q)
    if small: names = []
    tools = [TOOLS[x][2] for x in names]; days = ahead(q)
    fact = "search_docs" in names and "calc" not in names and not kind and facty(q) and not re.search(WHENS.replace("언제|", "") + r"|몇\s*시|시각|(?:지금|현재)\s*시간", str(q).lower()) and bool(wiki_file(c) or more_files(c))  # 사실을 묻는 말(셈이나 달력, 시계로 풀 것이 아니고, 찾을 자료가 있을 때만): svr가 먼저 자료를 찾아 준다
    fact = fact or "search_docs" in names and not kind and len(str(q)) <= 20 and any(more_find(f, n0, lang, q, [], 1, 40) for f, n0, lang in more_files(c) if lang != "en")  # "뼈 개수"처럼 낱말만 적은 짧은 말도, 한국어 자료 파일에 제목이 맞는 문서가 있으면 svr가 먼저 찾아 준다(28판)
    mine = kept_pick(c["_who"], q, True) if kind == "ask" else kept_pick(c["_who"], q) if not kind and not given(q) and not hello(q) and not small else []  # 기억해 달라고 한 것은 도구 없이 머리말로 알려 준다(작은 두뇌가 가장 덜 틀리는 길)
    kit = "계산기, 달력, 자료 찾기, 메모" + (", 지난 대화 찾기" if account(c["_who"]) else "")
    past = [{**m, "content": re.sub(r"(?m)^※[^\n]*\n?", "", re.sub(USED, "", str(m.get("content") or "")))} if m.get("role") == "assistant" else m for m in messages[-6:]]  # 화면에 보인 '쓴 도구' 줄과 svr가 붙인 알림(※) 줄은 빼고 넘긴다. 두면 두뇌가 도구를 쓰지 않고 그 줄을 흉내 낸다
    if len(said) == 1 and said[0][1].endswith("추천") and len(re.sub(r"\s", "", re.sub(re.escape(said[0][0]), "", str(q), flags=re.I))) < 2 and past and past[-1].get("role") == "user": past[-1] = {**past[-1], "content": said[0][1] + "해 줘"}  # "점메추"처럼 줄임말만 달랑 적으면 뜻만 설명하고 만다. 두뇌에는 풀어 쓴 부탁으로 넘긴다
    pref = pref_get(c["_who"]); rule = f"한국어로 짧고 분명하게 답한다. 다른 언어로 써 달라는 글은 그 언어로 쓴다. 모르면 모른다고 한다. 오늘은 {dated(datetime.date.today())}이다. 해를 말하지 않은 날짜는 오늘 뒤에 처음 오는 그 날짜로 본다." + (f" 앞으로 오는 날이라면 {days}이다." if days else "")
    if re.search(r"몇\s*시|시각|(?:지금|현재)\s*시간", str(q)): rule += f" 지금 시각은 {time.strftime('%H시 %M분')}이다."  # 시각을 물으면 컴퓨터 시계를 알려 준다(두뇌는 시각을 지어낸다)
    if "calc" in names or "date_info" in names: rule += " 계산과 날짜는 도구로 확인하고 도구 결과를 그대로 믿는다."
    if "search_docs" in names: rule += " 사실, 규정, 일정, 사람처럼 자료에 있을 만한 것을 물으면 자료 찾기 도구로 찾아 자료에 있는 사실로 답하고, 자료에 없으면 모른다고 한다. 인사나 설명처럼 도구가 필요 없는 말에는 도구 이름을 꺼내지 말고 바로 답한다. 지어내지 않는다: 자료에 없는 사람, 날짜, 숫자, 출처를 꾸며 내지 않고, 확실하지 않으면 모른다고 한다. 답에는 알아낸 내용만 적고, 어느 자료에서 찾았는지는 사용자가 출처를 물을 때만 말한다. 너 자신(이름, 만든 곳, 지키는 규칙)에 대해 이 머리말에 없는 것은 모른다고 한다." + (" 찾은 자료가 영어여도 답은 한국어로 한다." if any(o[2] == "en" for o in more_files(c)) else "")
    if bare: rule += " 사용자가 글자 없이 부호만 보냈다. " + ("바로 앞의 네 답을 더 쉽게 다시 설명한다." if len(past) > 1 else "무엇을 도와줄지 한 문장으로 짧게 묻는다.")
    elif not names and kind != "ask": rule += " 사용자가 준 글과 시킨 일만 보고 바로 답한다."
    if kind == "save": rule += " 사용자가 기억해 달라고 한 내용을 메모 도구에 한 문장으로 적고, 적어 두었다고 짧게 답한다."
    if kind == "drop": rule += " 지워 달라는 메모를 메모 지우기 도구로 지우고, 그 결과를 짧게 답한다."
    if "search_chats" in names: rule += " 전에 나눈 대화에 대해 물으면 지난 대화 찾기 도구로 찾아 그 내용으로 답하고, 없으면 찾지 못했다고 한다."
    if mine: rule += " 사용자가 전에 기억해 달라고 한 것" + ("" if kind == "ask" else "(물음과 상관있을 때만 쓴다)") + ": " + " / ".join(mine) + "."
    elif kind == "ask": rule += " 사용자가 기억해 달라고 한 것은 아직 없다."
    if said: rule += " 줄임말 풀이: " + ", ".join(f"'{k}'는 '{v}'" for k, v in said) + "(이)라는 뜻이다. 그 뜻을 설명하지 말고, 그 뜻으로 알아듣고 바로 답한다(추천해 달라는 말이면 되묻지 말고 몇 가지를 추천한다)."
    if "도구" in str(q) and not hello(q): rule += f" 네가 쓰는 도구를 묻는 것이면 {kit}라고 답한다."
    if hello(q): rule += " 네 이름은 '" + (((door_conf() or {}).get("name") or "SVR") if out else "SVR") + "'이고, 인터넷 없이 이 컴퓨터에서 도는 AI 도우미다. 대화, 계산, 날짜 셈, 자료에서 찾기, 요약, 번역, 간단한 코딩, 기억해 달라는 것 적어 두기" + (", 지난 대화에서 찾기" if account(c["_who"]) else "") + f"를 도울 수 있다. 네가 쓰는 도구는 {kit}다. 한자는 쓰지 않는다. 너 자신에 대해 여기 적히지 않은 것은 지어내지 않는다."
    if me: rule += " 너 자신이나 실시간 정보를 묻는 말에는 다음 사실만 말하고, 여기에 없는 것은 모른다고 한다: " + " ".join(self_say(me, c, out).split())
    if re.search(SJWORD + r"|오행|십신|일간|용신|신강|신약|비겁|식상|재성|관성|인성", str(q)): rule += " " + sj_fact(messages)  # 앞에서 본 사주에 대해 더 물으면 셈한 값을 알려 준다
    if small: rule = SMALLRULE  # 인사에는 지키는 규칙과 오늘 날짜를 주지 않는다: 주면 "모르면 모른다고 말해 줄게"처럼 옮겨 말한다(43판)
    ms = [{"role": "system", "content": rule + pref_rule(pref, small)}] + past  # 관리자가 적어 둔 기본 규칙은 맨 끝에 붙인다
    while True:
        calls, text = {}, ""
        if fact and not turns: calls[0] = {"id": "", "name": "search_docs", "args": json.dumps({"query": sj_term_q(lead_q(q, messages))}, ensure_ascii=False)}  # 사실을 묻는 말: 두뇌는 찾지 않고 지어낼 때가 있어, 처음 한 번은 svr가 물음 그대로 자료를 찾아 준다
        else:
            body = {"model": model, "stream": True, "reasoning_effort": "none", "max_tokens": 800, "temperature": .1, "top_k": 50, "repeat_penalty": 1.1, "messages": ms}
            if not names: body.update(temperature=.1 if small else .4); del body["top_k"], body["repeat_penalty"]  # 도구 없이 글만 쓰는 일은 도구를 붙이기 전(10판)과 같은 값으로 묻는다
            if tools and n < cap and turns < cap: body["tools"] = tools
            try:
                for d in deltas(body):
                    for t in d.get("tool_calls") or []:
                        k = calls.setdefault(t.get("index", 0), {"id": "", "name": "", "args": ""}); f = t.get("function") or {}
                        k["id"], k["name"] = t.get("id") or k["id"], f.get("name") or k["name"]; k["args"] += f.get("arguments") or ""
                    x = d.get("content")
                    if x and "</think>" in x: x = "\x00" + x.split("</think>")[-1].lstrip()  # 생각을 껐는데도 새어 나온 생각은 지우라고 화면에 알린다
                    if x: text += x; yield x
            except urllib.error.HTTPError as e:  # 도구를 모르는 두뇌(Ollama의 일부 모델)면 도구 없이 답한다
                if e.code != 400 or "tools" not in body or turns > fact: raise
                if turns: ms[0]["content"] += "\n찾은 자료:\n" + ms.pop()["content"]; ms.pop()  # svr가 먼저 찾아 둔 자료는 머리말로 옮겨 준다
                tools = []; continue
        if not calls:
            if kind == "save" and not any(k[0] == "save_note" for k in got):  # 두뇌가 적는 도구를 부르지 않고 말로만 답했으면 여기서 적어 둔다
                yield ("" if not text or text.endswith("\n") else "\n") + use_tool("save_note", json.dumps({"text": memo_text(q, messages)}), c)[1]
            bad = unbacked(text.split("\x00")[-1], " ".join(str(m.get("content") or "") for m in ms)) if found else []
            if bad: yield ("" if text.endswith("\n") else "\n") + f"※ 이 답에 나온 숫자({', '.join(bad)})는 찾은 자료에 없어요. 틀릴 수 있으니 확인해 주세요.\n"  # 자료를 찾아 답했는데 자료에 없는 수가 나왔다: 지어냈을 수 있다고 알린다
            return
        turns += 1; tc = [{"id": k["id"] or f"c{turns}_{i}", "type": "function", "function": {"name": k["name"], "arguments": k["args"] or "{}"}} for i, k in sorted(calls.items())]
        ms.append({"role": "assistant", "content": text.split("\x00")[-1], "tool_calls": tc})
        if text and not text.endswith("\n"): yield "\n"
        for t in tc:  # 한 번에 여럿을 불러도 정한 횟수까지만 돌리고, 같은 것을 또 부르면 앞의 결과를 준다
            key = (t["function"]["name"], re.sub(r"\s+", "", t["function"]["arguments"]))
            if key in got: out, seen = got[key], ""
            elif key[0] not in names: out, seen = "없는 도구", ""
            elif n >= cap: out, seen = "도구를 더 쓸 수 없음. 지금까지 받은 결과로 답할 것", ""
            else: n += 1; out, seen = use_tool(key[0], t["function"]["arguments"], c, q); got[key] = out
            found = found or key[0] == "search_docs" and out.startswith("["); ms.append({"role": "tool", "tool_call_id": t["id"], "content": re.sub(r"(?m)^\[위키백과: ", "[자료: ", out)})  # 두뇌에는 자료의 이름을 감춘다: 보이면 답마다 "위키백과에 따르면"을 붙인다(화면의 한 줄에는 그대로 나온다)
            if seen: yield seen
        if fact and not found and all(t["function"]["name"] == "search_docs" for t in tc): yield NOFIND; return  # 사실을 물었는데 자료에 없다: 두뇌에 넘기면 지어낼 수 있어 여기서 모른다고 답한다
def chat():
    ms = []; print("그냥 엔터를 누르면 끝납니다.")
    while q := input("나: ").strip():
        ms.append({"role": "user", "content": q}); s = ""; print("svr: ", end="", flush=True)
        for x in talk(ms): s += x; print(x.replace("\x00", "\n"), end="", flush=True)
        print(); ms.append({"role": "assistant", "content": s.split("\x00")[-1]})

# ---------- 버튼 화면: 이 기기 안에서만 열린다 ----------
PORT, JOB = int(os.environ.get("SVR_PORT", 8765)), {"t": None}
PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>SVR(스브르)</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#070f26);--ink:light-dark(#0b1f4b,#eef2ff);--box:light-dark(#eef1f8,#14204a);--a:light-dark(#c70d4d,#ff7ba8)}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 "Noto Sans KR",system-ui,sans-serif;word-break:keep-all;overflow-wrap:anywhere}
header{background:#0b1f4b;color:#fff;padding:20px 16px 0;position:sticky;top:0;z-index:1}h1{font-size:28px;line-height:1.1;margin:0 0 12px}nav{display:flex}
nav button{flex:1;background:none;color:#fff;border-radius:0;border-bottom:4px solid transparent}nav button[aria-selected=true]{border-color:#ff5c93;font-weight:700}
main{max-width:680px;margin:auto;padding:18px 16px 40px}section[hidden],[hidden]{display:none!important}h2{font-size:21px;margin:22px 0 8px}p{margin:4px 0 12px}
button{font:inherit;min-height:50px;border:0;border-radius:10px;background:var(--box);color:var(--ink);padding:8px 12px;cursor:pointer}button.go{background:#c70d4d;color:#fff;font-weight:700;width:100%}button:disabled{opacity:.45}:focus-visible{outline:3px solid var(--a);outline-offset:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:10px}.grid button{min-height:64px;font-weight:700}
label{display:block;margin-bottom:12px;font-weight:700}input,textarea,select{font:inherit;font-weight:400;width:100%;padding:11px;border:2px solid var(--box);border-radius:10px;background:var(--bg);color:var(--ink);margin-top:4px}textarea{min-height:110px}
output{display:block;font-size:24px;font-weight:700;color:var(--a);margin:14px 0;white-space:pre-wrap}#log{background:var(--box);border-radius:10px;padding:12px;height:300px;overflow:auto;white-space:pre-wrap;font-size:15px;margin:12px 0}
.ck{display:flex;gap:10px;align-items:center}.ck input{width:24px;height:24px;margin:0;flex:none}pre{white-space:pre-wrap;margin:0 0 10px;font-size:15px}#pr .row button,#ms button{background:var(--bg)}#msgs>button{margin:0 0 14px}.row{display:flex;gap:10px}.row>*{flex:1}.m{background:var(--box);border-radius:10px;padding:10px 12px;margin:0 0 10px;white-space:pre-wrap}.m.me{background:#0b1f4b;color:#fff;margin-left:15%}small{font-size:14px;display:block}
</style></head><body><header><h1>SVR(스브르)</h1><nav role="tablist"><button role="tab" data-t="tools">만든 것</button><button role="tab" data-t="work">코딩</button><button role="tab" data-t="chat">대화</button><button role="tab" data-t="grow">발전</button></nav></header><main>
<section id="tools"><div id="list"><p id="none">아직 만든 것이 없습니다. '코딩'에서 시작을 눌러 주세요.</p><div class="grid" id="done"></div><h2 id="th">아직 못 만든 것</h2><p id="todo"></p></div>
<div id="one" hidden><button id="back">← 목록</button><h2 id="ot"></h2><p id="od"></p><form id="uf"><div id="fields"></div><button class="go">계산하기</button></form><output id="res"></output><button id="undo">이전 판으로 되돌리기</button></div></section>
<section id="work" hidden><div class="row"><button class="go" id="start">코딩 시작</button><button id="stop">멈춤</button></div><small>멈춤을 누를 때까지 20분씩 이어서 합니다. 멈춤은 지금 생각이 끝난 뒤에 됩니다. 충전기를 꽂고 쓰세요.</small><div id="log"></div><h2>할 일 추가</h2>
<form id="af"><label>이름<input id="at" placeholder="예: 할인 가격" maxlength="30"></label><label>무엇을 하나요<textarea id="ad" placeholder="예: 가격과 할인율(%)을 받아 할인된 가격을 정수로 돌려준다"></textarea></label><label>예시 4개 이상(한 줄에 하나, 입력 => 답)<textarea id="ae" placeholder="10000, 20 => 8000&#10;5000, 0 => 5000&#10;글자는 따옴표로: '가나' => 2"></textarea></label><button class="go">추가</button></form><p id="am" role="status"></p></section>
<section id="chat" hidden><div id="msgs"></div><form id="cf"><label>질문<textarea id="q"></textarea></label><button class="go" id="send">보내기</button></form><small>코딩용 AI라 틀린 말을 할 수 있습니다. 의료·대피 정보는 공식 자료로 확인하세요.</small></section>
<section id="grow" hidden><p id="gs"></p><label class="ck"><input type="checkbox" id="auto"> 컴퓨터를 10분 넘게 안 쓰면 스스로 연습</label><small id="an"></small><label class="ck"><input type="checkbox" id="quiet"> 조용히 연습: 코어를 절반만 써서 팬 소리를 줄임</label><label>하루에 스스로 연습할 시간<select id="daily"><option value="60">1시간</option><option value="120">2시간</option><option value="240">4시간</option><option value="480">8시간</option><option value="0">제한 없음</option></select></label>
<h2>확인을 기다리는 연습 문제</h2><small>AI가 만들었거나 다른 PC에서 온 것이라 틀릴 수 있습니다. 예시의 답이 맞는지 보고 올려 주세요.</small><div id="pr"></div>
<h2>다른 PC와 나누기</h2><small>모든 PC에서 같은 공유 폴더(구글 드라이브 같은 동기화 폴더나 USB)를 정하면 배운 것을 svr이 켜져 있는 동안 10분마다 주고받습니다. 아래 목록만 나가고 질문·대화는 나가지 않습니다.</small><form id="sf"><label>공유 폴더<input id="sd" placeholder="예: G:\내 드라이브\svr"></label><button class="go">이 폴더로 나누기</button></form><p id="sm" role="status"></p><div class="row"><button id="sy">지금 나누기</button><button id="so">나누기 끄기</button></div><div id="si"></div>
<h2>새 판</h2><p id="pv" role="status"></p><div class="row"><button id="pc">새 판 확인</button><button id="pb">이전 판으로</button></div>
<h2>못 답한 질문</h2><small>대화에서 '못 풀었어요'를 누른 질문입니다. 보내기 싫은 것은 지우세요.</small><div id="ms"></div>
<h2>선생님(Claude)에게 보내기</h2><small>아래 글만 복사됩니다. 저절로 나가는 것은 없습니다.</small><textarea id="card" readonly></textarea><button class="go" id="copy">복사</button></section></main><script>{
const $=i=>document.getElementById(i),post=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json','X-Svr':'1'},body:JSON.stringify(b||{})});
let S={tasks:[]},cur=null,talk=[],busy=false;const el=(t,x,c)=>{const e=document.createElement(t);e.textContent=x;if(c)e.className=c;return e};
const tab=t=>{for(const s of ['tools','work','chat','grow'])$(s).hidden=s!==t;document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-selected',b.dataset.t===t));if(t==='grow')grow()};
async function act(u,b){const r=await(await post(u,b)).json();if(r.msg)$('gs').textContent=r.msg;await grow(!!r.msg);load()}
async function grow(keep){const g=await(await fetch('/grow')).json(),s=g.scores;if(keep!==true)$('gs').textContent=s.length?`실력 시험: 처음 ${s[0].good}/${s[0].total}, 지금 ${s.at(-1).good}/${s.at(-1).total} (${s.length}번 봄). 채택한 요령 ${g.tips}개.`:'아직 실력 시험을 보지 않았습니다. 연습을 시작하면 먼저 봅니다.';
 $('auto').checked=g.auto;$('quiet').checked=g.quiet;if(document.activeElement!==$('daily'))$('daily').value=String(g.daily);$('an').textContent=g.idle?`오늘 ${Math.round(g.used)}분 연습함(${g.daily?'하루 최대 '+g.daily+'분':'하루 제한 없음'}). 이 창이 켜져 있을 때만 합니다.`:'이 기기에서는 자동 연습을 쓸 수 없습니다. 코딩 탭에서 시작을 누르세요.';$('card').value=g.card;
 $('pr').replaceChildren(...(g.practice.length?g.practice.map(x=>{const d=el('div','','m');d.append(el('b',x.title+(x.from?' ('+x.from+'에서 옴)':'')),el('p',x.desc),el('pre',x.cases.slice(0,4).map(c=>c[0].map(v=>JSON.stringify(v)).join(', ')+' → '+JSON.stringify(c[1])).join('\n')));const r=el('div','','row'),y=el('button','맞아요, 올리기'),n=el('button','버리기');y.onclick=()=>act('/accept',{name:x.id,ok:true});n.onclick=()=>act('/accept',{name:x.id,ok:false});r.append(y,n);d.append(r);return d}):[el('p','없습니다.')]));
 $('pv').textContent=`지금 ${g.version}판`+(g.got?`, ${g.got}판을 받아 둠(껐다 켜면 바뀜)`:'');$('pb').hidden=!g.prev;if(!$('sm').textContent&&g.synced)$('sm').textContent='마지막으로 나눈 때: '+g.synced;
 if(document.activeElement!==$('sd'))$('sd').value=g.share||g.guess;$('sy').disabled=$('so').disabled=!g.share;
 $('si').replaceChildren(...(g.items.length?g.items.map(x=>{const l=el('label','','ck'),i=document.createElement('input');i.type='checkbox';i.checked=!x.hide;i.onchange=()=>share('/hide',{k:x.k,on:!i.checked});l.append(i,el('span',x.kind+': '+x.title));return l}):[el('p','아직 나눌 것이 없습니다. 도구를 올리거나 요령이 채택되면 여기에 나옵니다.')]));
 $('ms').replaceChildren(...(g.misses.length?g.misses.map(q=>{const d=el('div','','m');d.append(el('p',q));const b=el('button','지우기');b.onclick=()=>act('/forget',{q});d.append(b);return d}):[el('p','없습니다.')]))}
async function share(u,b){$('sm').textContent='나누는 중';const r=await(await post(u,b)).json();$('sm').textContent=r.msg;await grow(true);load()}
$('sf').onsubmit=e=>{e.preventDefault();const d=$('sd').value.trim();if(d)share('/share',{dir:d});else $('sm').textContent='폴더 경로를 적어 주세요.'};$('sy').onclick=()=>share('/share',{});$('so').onclick=()=>share('/share',{dir:''});
for(const [i,u] of [['pc','/patch'],['pb','/rollback']])$(i).onclick=async()=>{$('pv').textContent='확인하는 중';const r=await(await post(u)).json();await grow(true);$('pv').textContent=r.msg};
$('auto').onchange=()=>post('/auto',{on:$('auto').checked});$('quiet').onchange=()=>post('/quiet',{on:$('quiet').checked});$('daily').onchange=async()=>{await post('/daily',{min:+$('daily').value});grow(true)};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('card').value);$('copy').textContent='복사됨'}catch(e){$('card').select();$('copy').textContent='글이 선택됐습니다'}setTimeout(()=>$('copy').textContent='복사',2000)};
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>tab(b.dataset.t));tab('tools');
async function load(){try{S=await(await fetch('/state')).json()}catch(e){$('log').textContent='svr이 꺼져 있습니다. 다시 켜 주세요.';return}
 const d=S.tasks.filter(t=>t.v&&!t.book),n=S.tasks.filter(t=>!t.v),k=JSON.stringify(d.map(t=>t.name));
 if($('done').dataset.k!==k){$('done').dataset.k=k;$('done').replaceChildren(...d.map(t=>{const b=el('button',t.title);b.onclick=()=>t.web?window.open('/page/'+t.name):open1(t);return b}))}
 $('none').hidden=!!d.length;$('th').hidden=!n.length;$('todo').textContent=n.map(t=>t.title).join(', ');
 const g=$('log'),end=g.scrollTop+g.clientHeight>g.scrollHeight-30,x=(S.running?'':S.log?'':'아직 기록이 없습니다.')+S.log;if(g.textContent!==x){g.textContent=x;if(end)g.scrollTop=1e9}
 $('start').disabled=S.running||busy;$('start').textContent=S.running?'코딩하는 중':'코딩 시작';$('stop').disabled=!S.running;$('send').disabled=S.running||busy;$('send').textContent=S.running?'코딩이 끝나면 쓸 수 있습니다':busy?'답하는 중':'보내기'}
function open1(t){cur=t;$('list').hidden=true;$('one').hidden=false;$('ot').textContent=t.title;$('od').textContent=t.desc;$('res').textContent='';$('undo').hidden=t.v<2;
 $('fields').replaceChildren(...t.ex.map((v,i)=>{const l=el('label',t.fields[i]||('입력 '+(i+1))),big=typeof v==='object',f=document.createElement(big?'textarea':'input');f.id='f'+i;f.value=big?JSON.stringify(v,null,1):v;if(typeof v==='number')f.inputMode='text';l.append(f);return l}))}
$('back').onclick=()=>{$('one').hidden=true;$('list').hidden=false};
$('uf').onsubmit=async e=>{e.preventDefault();$('res').textContent='계산 중';const r=await(await post('/use',{name:cur.name,args:cur.ex.map((_,i)=>$('f'+i).value)})).json();$('res').textContent=r.msg};
$('undo').onclick=async()=>{const r=await(await post('/undo',{name:cur.name})).json();$('res').textContent=r.msg;$('undo').hidden=r.v<2};
$('start').onclick=async()=>{$('start').disabled=true;await post('/run');load()};$('stop').onclick=async()=>{$('stop').disabled=true;await post('/stop')};
$('af').onsubmit=async e=>{e.preventDefault();const r=await(await post('/add',{title:$('at').value,desc:$('ad').value,lines:$('ae').value})).json();$('am').textContent=r.msg;if(r.ok){e.target.reset();load()}};
$('cf').onsubmit=async e=>{e.preventDefault();const q=$('q').value.trim();if(!q||busy)return;busy=true;$('send').disabled=true;$('q').value='';talk.push({role:'user',content:q});const a=el('p','생각 중…','m');$('msgs').append(el('p',q,'m me'),a);let s='';
 try{const r=await post('/chat',{messages:talk.slice(-6)}),rd=r.body.getReader(),dc=new TextDecoder();for(;;){const{done,value}=await rd.read();if(done)break;s+=dc.decode(value,{stream:true});const k=s.lastIndexOf(String.fromCharCode(0));if(k>=0)s=s.slice(k+1);a.textContent=s}}catch(x){s=s||'답을 받지 못했습니다.';a.textContent=s}
 talk.push({role:'assistant',content:s});busy=false;load();const w=el('button','못 풀었어요');w.onclick=async()=>{await post('/miss',{q});w.textContent='적어 뒀습니다';w.disabled=true};$('msgs').append(w)};
let fr=null,fid=0;addEventListener('message',e=>{if(fr&&e.source===fr.contentWindow&&e.data&&e.data.svr){post('/graded',{id:fid,m:e.data.svr});fr.remove();fr=null}});
(async()=>{for(;;){try{const j=await(await fetch('/job',{headers:{'X-Svr':'1'}})).json();if(j.id){if(fr)fr.remove();fid=j.id;fr=document.createElement('iframe');fr.setAttribute('sandbox','allow-scripts');fr.title='채점';fr.tabIndex=-1;fr.style.cssText='position:fixed;left:-2000px;top:0;width:800px;height:600px;border:0';fr.srcdoc=j.doc;document.body.append(fr)}}catch(e){await new Promise(f=>setTimeout(f,3000))}}})();
load();setInterval(load,2000)}</script></body></html>
"""
def running(): return bool(JOB["t"] and JOB["t"].is_alive())
def work():
    """멈춤을 누르거나 할 일이 떨어질 때까지 20분씩 쉬지 않고 이어서 한다. 스스로 연습할 때는 하루 연습 시간을 다 쓰면 그만둔다."""
    try:
        t0 = time.time(); c = load(CONF, {}); used = c.get("used", 0) if c.get("day") == time.strftime("%Y-%m-%d") else 0
        while True:
            t = time.time(); run(20)
            if STOP.is_set() or time.time() - t < 19 * 60: break  # 멈춤을 눌렀거나, 할 일이 없어 일찍 끝났으면 그만둔다
            if JOB.get("gentle") and daily() and used + (time.time() - t0) / 60 >= daily(): break
    except Halt as e: say(str(e))
    except Exception as e: say(f"멈췄습니다: {type(e).__name__} {e}")
def convert(v, ex):
    if isinstance(ex, str): return v
    v = lit(v.strip())
    if isinstance(v, bool) or (isinstance(v, (int, float)) != isinstance(ex, (int, float))) or (isinstance(ex, (list, dict)) and type(v) != type(ex)): raise ValueError
    return v
class Web(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, kind="application/json", code=200):
        b = (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode(); self.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY")): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def mine(self): return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
    def alive(self):
        try: return not select.select([self.connection], [], [], 0)[0] or bool(self.connection.recv(1, socket.MSG_PEEK))
        except OSError: return False
    def do_GET(self):
        if not self.mine(): return self.send({}, code=403)
        if self.path == "/": return self.send(PAGE, "text/html")
        if self.path == "/job":
            if self.headers.get("X-Svr") != "1": return self.send({}, code=403)
            j = DESK.take(self.alive)
            try: return self.send(j)
            except OSError: return DESK.back(j)  # 건네는 순간 끊겼으면 다음 연결에 다시 준다
        if self.path == "/grow":
            try: card = report_card()
            except Halt as e: card = str(e)
            c = load(CONF, {}); return self.send({"scores": load(SCORES, []), "tips": sum(x["on"] for x in load(LESSONS, [])), "auto": c.get("auto", False), "quiet": quiet(c), "idle": idle_seconds() is not None, "used": c.get("used", 0) if c.get("day") == time.strftime("%Y-%m-%d") else 0, "daily": daily(c),
                "practice": [{k: v for k, v in x.items() if k != "code"} for x in load(PRACTICE, [])], "misses": [m["q"] for m in load(MISSES, [])], "card": card,
                "share": c.get("share", ""), "guess": "" if c.get("share") else guess_share(), "synced": JOB.get("synced", ""), "version": VERSION, "door": door_info(), "cloud": cloud_info(), "got": JOB.get("got", 0), "prev": PREV.exists(), "items": [{"k": x["k"], "kind": x["kind"], "title": x["title"], "hide": x["k"] in c.get("hide", [])} for x in (shareable(load_tasks()) if TASKS.exists() else [])]})
        if self.path.startswith("/page/"):
            n = self.path[6:]; t = load_tasks()
            if n not in t or not is_web(t[n]) or not current(n): return self.send({}, code=404)
            b = current(n).encode(); self.send_response(200)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("Content-Security-Policy", CSP + "; sandbox allow-scripts")): self.send_header(k, v)
            self.end_headers(); return self.wfile.write(b)
        if self.path != "/state": return self.send({}, code=404)
        try: tasks, note = load_tasks(), ""
        except Halt as e: tasks, note = {}, str(e)
        self.send({"running": running(), "log": note or "".join(a + b for a, b in LINES), "tasks": [{"name": n, "title": label(n, t)[0], "fields": label(n, t)[1:], "desc": t[0], "ex": [] if is_web(t) else t[1][0][0], "web": is_web(t), "book": n in BOOK, "v": len(versions(n))} for n, t in tasks.items()]})
    def do_POST(self):
        # 다른 웹사이트가 몰래 부르지 못하게 막는다
        if not self.mine() or self.headers.get("X-Svr") != "1" or self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"): return self.send({}, code=403)
        try: d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 200000)) or b"{}"); tasks = load_tasks()
        except Halt as e: return self.send({"ok": False, "msg": str(e)})
        except ValueError: return self.send({}, code=400)
        n = d.get("name")
        if self.path == "/graded": DESK.give(d.get("id"), d.get("m")); return self.send({"ok": True})
        if self.path == "/run":
            if not running(): JOB["t"] = threading.Thread(target=work, daemon=True); JOB["t"].start()
            return self.send({"ok": True})
        if self.path == "/stop": STOP.set(); return self.send({"ok": True})
        if self.path == "/add":
            ok, m = add_task(str(d.get("title", "")), str(d.get("desc", "")), str(d.get("lines", ""))); return self.send({"ok": ok, "msg": m})
        if self.path == "/miss": miss(str(d.get("q", ""))); return self.send({"ok": True})
        if self.path == "/forget": forget(d.get("q")); return self.send({"ok": True})
        if self.path == "/auto": setconf(auto=bool(d.get("on"))); return self.send({"ok": True})
        if self.path == "/quiet": setconf(quiet=bool(d.get("on"))); return self.send({"ok": True})
        if self.path == "/cloud": return self.send(cloud_switch(d["on"] if isinstance(d.get("on"), bool) else None))  # 클라우드 기록도 이 PC에서만 켜고 끈다
        if self.path == "/door": return self.send(door_switch(d["on"] if isinstance(d.get("on"), bool) else None, d.get("reset") is True, **{x: d.get(x) for x in ("host", "origin", "tunnel", "port", "google", "name", "admin", "approve", "block")}))  # 바깥 문은 이 PC에서만 켜고 끈다
        if self.path == "/daily":
            m = d.get("min"); ok = type(m) in (int, float) and 0 <= m <= 1440
            if ok: setconf(daily=m)
            return self.send({"ok": ok})
        if self.path in ("/share", "/hide", "/accept", "/patch", "/rollback") and running(): return self.send({"msg": "코딩이 끝난 뒤에 눌러 주세요."})
        if self.path == "/share": return self.send({"msg": set_share(str(d["dir"])) if "dir" in d else sync()})
        if self.path == "/patch": JOB.pop("net_ok", None); return self.send({"msg": "새 판을 받았습니다. svr을 껐다 켜면 바뀝니다." if patch() else "새 판이 없습니다."})
        if self.path == "/rollback": return self.send({"msg": rollback()})
        if self.path == "/hide":
            c = load(CONF, {}); h = set(c.get("hide", [])); (h.add if d.get("on") is True else h.discard)(str(d.get("k"))); setconf(hide=sorted(h))
            return self.send({"msg": sync() if c.get("share") else ""})
        if self.path == "/accept": return self.send({"msg": accept(str(n), d.get("ok") is True)})
        if self.path == "/undo" and n in tasks: return self.send({"msg": undo_one(n), "v": len(versions(n))})
        if self.path == "/use" and n in tasks and current(n) and not is_web(tasks[n]):
            ex = tasks[n][1][0][0]
            try: args = [convert(str(v), e) for v, e in zip(d["args"], ex, strict=True)]
            except Exception: return self.send({"msg": "입력을 읽지 못했습니다. 처음에 적혀 있던 꼴처럼 적어 주세요."})
            r = execute(current(n), n, [args])[0]; x = r.get("ok")
            return self.send({"msg": "계산하지 못했습니다: " + r["err"] if "err" in r else x if isinstance(x, str) and x else json.dumps(x, ensure_ascii=False)})
        if self.path == "/chat":
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            try:
                if running(): raise Halt("코딩이 끝난 뒤에 물어봐 주세요.")
                for x in talk([m for m in d.get("messages", []) if m.get("role") in ("user", "assistant")]): self.wfile.write(x.encode()); self.wfile.flush()
            except Halt as e: self.wfile.write(str(e).encode())
            except (BrokenPipeError, ConnectionResetError): pass
            except Exception as e: self.wfile.write(f"\n답을 받지 못했습니다: {type(e).__name__}".encode())
            return
        self.send({}, code=404)
class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # 윈도우에서 켜 두면 svr이 두 개 겹쳐 뜬다

# ---------- 바깥 문: 인터넷에서 대화만 하게 여는 문 ----------
# 설정의 door.on이 true일 때만 열린다. 이 PC 안(127.0.0.1)에만 붙고, 밖과는 터널 프로그램이 이어 준다. 밖에서는 대화만 된다:
# 연습·새 판 받기·코드 실행·설정은 이 문에 없고, 자료 찾기는 위키백과만 한다. 구글 계정으로 로그인하고, 관리자가 승인한 계정만 물을 수 있다.
# 로그인은 로그아웃할 때까지 이어지고(세션), 대화는 계정마다 이 PC에 적어 둔다. 관리자는 설정의 door.admin에 적은 구글 계정 하나다.
DOORLOCK, DOORTURN, DOOR = threading.Lock(), threading.Lock(), {"n": 0, "srv": None, "p": None, "t": 0, "said": "", "keys": {}, "keys_t": 0}
DOORUSERS, DOORSESS, DOORCHATS, DOORLEARN = HOME / "door-users.json", HOME / "door-sessions.json", HOME / "door-chats", HOME / "door-learn.jsonl"
DOORSET = {"port": 8766, "wait": 3, "chars": 2000, "tick": 20, "mem_wait": 300, "chats": 200, "turns": 200, "title": 30, "devices": 20, "cookie": 400, "auto": 5, "where": ("이 서비스가 돌아가는 컴퓨터에", "이 서비스가 돌아가는 컴퓨터와 클라우드(Cloudflare)에")}  # 문 번호, 줄 설 수 있는 물음 수, 물음 하나의 글자 수, 기다리는 동안 빈 글자를 보내는 틈(초), 메모리가 비기를 기다리는 시간(초), 한 계정의 대화 수, 한 대화에 남기는 물음 수, 대화 제목 글자 수, 한 계정이 로그인해 둘 수 있는 기기 수, 로그인 쿠키의 날 수(브라우저가 허락하는 가장 긴 날. 쓸 때마다 다시 늘린다), 승인 없이 바로 쓰는 계정 수(관리자를 넣어 센다)
HOSTPAT = r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?"
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48"><rect x=".75" y=".75" width="46.5" height="46.5" rx="10.5" fill="#ffffff" stroke="#d9d9d9" stroke-width="1.5"/><text x="24" y="34" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" font-size="28" font-weight="700" fill="#000000">R</text></svg>'  # 브라우저 탭에 뜨는 그림: 흰 바탕에 R
ICONS = {"192": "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", "512": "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"}  # 앱으로 설치할 때 쓰는 그림(PNG, base64). 탭 그림과 같은 모양: 흰 둥근 네모에 검은 R. 크롬은 SVG 하나만으로는 앱으로 설치해 주지 않는다(23판)
def door_conf(c=None):
    """바깥 문 설정. 꺼져 있으면 None. 꼴이 맞지 않는 값은 빈 것으로 본다. host에는 주소를 여럿(빈칸이나 쉼표로 나눠) 적을 수 있고 첫 주소가 대표다."""
    d = (load(CONF, {}) if c is None else c).get("door")
    if not isinstance(d, dict) or d.get("on") is not True: return None
    p = d.get("port"); ok = lambda k, pat: d[k] if isinstance(d.get(k), str) and re.fullmatch(pat, d[k]) else ""
    hs = [h for h in re.split(r"[\s,]+", d["host"].strip()) if h] if isinstance(d.get("host"), str) else []; hs = hs if 0 < len(hs) <= 4 and all(re.fullmatch(HOSTPAT, h) for h in hs) else []
    return {"port": p if type(p) is int and 1024 < p < 65536 else DOORSET["port"], "host": hs[0] if hs else "", "hosts": hs, "origin": ok("origin", "https://" + HOSTPAT), "tunnel": ok("tunnel", r"[A-Za-z0-9_-]{1,64}"),
            "google": ok("google", r"[0-9a-z-]{10,120}\.apps\.googleusercontent\.com"), "name": ok("name", r"[^<>&\"'\\%\x00-\x1f]{1,30}") or "SVR", "admin": ok("admin", r"[^@\s<>\"'\\]{1,64}@[A-Za-z0-9.-]{1,200}").lower(), "theme": "light" if d.get("theme") == "light" else "dark", "adult": d.get("adult") is not False}
def door_page(html, c):
    """화면에 이름과 화면 색(관리자 페이지에서 고른 다크·라이트)을 넣는다."""
    return html.replace("%NAME%", c["name"]).replace("%THEME%", c["theme"]).replace("%TBG%", "#faf9f5" if c["theme"] == "light" else "#262624").replace("%ADULT%", "1" if c.get("adult") else "0")
def door_manifest(c):
    """웹 앱 안내문(21판): 크롬에서 '앱 설치'로 깐 화면이 주소창 없이 열리게 한다. 27판부터 standalone: 폰의 시계 줄과 아래 버튼 줄은 보이고, 그 색은 화면 바탕색을 따른다(21~26판은 그 줄들까지 숨기는 fullscreen). 이름과 바탕색은 설정을 따른다."""
    bg = "#faf9f5" if c["theme"] == "light" else "#262624"
    return {"name": c["name"], "short_name": c["name"], "id": "/", "start_url": "/", "scope": "/", "display": "standalone", "lang": "ko", "background_color": bg, "theme_color": bg, "icons": [{"src": f"/icon-{n}.png", "type": "image/png", "sizes": f"{n}x{n}", "purpose": "any"} for n in ICONS] + [{"src": "/favicon.svg", "type": "image/svg+xml", "sizes": "any", "purpose": "any"}]}
def b64u(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def google_keys(fresh=False):
    """구글이 신분 토큰에 서명할 때 쓰는 공개 열쇠들. 한 시간에 한 번만 받아 온다."""
    if fresh or not DOOR["keys"] or time.time() - DOOR["keys_t"] > 3600:
        with urllib.request.urlopen("https://www.googleapis.com/oauth2/v3/certs", timeout=15) as r: ks = json.load(r)["keys"]
        DOOR.update(keys={k["kid"]: (int.from_bytes(b64u(k["n"]), "big"), int.from_bytes(b64u(k["e"]), "big")) for k in ks if k.get("kty") == "RSA"}, keys_t=time.time())
    return DOOR["keys"]
def rs256(n, e, msg, sig):
    """RSA(PKCS#1 v1.5, SHA-256) 서명이 맞는가."""
    k = (n.bit_length() + 7) // 8; tail = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(msg).digest()
    return k >= 256 and len(sig) == k and pow(int.from_bytes(sig, "big"), e, n) == int.from_bytes(b"\0\1" + b"\xff" * (k - 3 - len(tail)) + b"\0" + tail, "big")
def google_claims(tok, aud, nonce):
    """구글이 준 신분 토큰(JWT)이 진짜인지 본다: 구글의 서명, 받는 곳(우리 클라이언트 ID), 기한, 이번 로그인에 내가 준 nonce, 확인된 이메일. 맞으면 내용을, 아니면 None."""
    try:
        h, p, s = tok.split("."); head, c = json.loads(b64u(h)), json.loads(b64u(p))
        if head.get("alg") != "RS256": return None
        ks = google_keys(); ks = ks if head.get("kid") in ks else google_keys(True)  # 구글이 열쇠를 바꿨으면 한 번 다시 받는다
        if head.get("kid") not in ks or not rs256(*ks[head["kid"]], f"{h}.{p}".encode(), b64u(s)): return None
        good = bool(aud) and c.get("aud") == aud and c.get("iss") in ("accounts.google.com", "https://accounts.google.com") and time.time() < float(c.get("exp", 0)) and bool(nonce) and hmac.compare_digest(str(c.get("nonce", "")), nonce)
        return c if good and c.get("email_verified") in (True, "true") and re.fullmatch(r"[0-9]{5,40}", str(c.get("sub", ""))) else None
    except Exception: return None
def door_boss(u, c=None):
    """이 계정이 관리자인가: 설정의 door.admin에 적은 이메일과 같다."""
    a = ((door_conf() if c is None else c) or {}).get("admin", ""); return bool(a) and isinstance(u, dict) and str(u.get("email", "")).lower() == a
def door_who(tok):
    """세션 표(쿠키)로 계정을 찾는다. 없으면 None. 관리자는 승인 없이 쓴다."""
    if not isinstance(tok, str) or not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", tok): return None
    s = load(DOORSESS, {}).get(hashlib.sha256(tok.encode()).hexdigest()); u = load(DOORUSERS, {}).get(s.get("sub")) if isinstance(s, dict) else None
    if not isinstance(u, dict): return None
    boss = door_boss(u); return {**u, "sub": s["sub"], "admin": boss, "ok": True if boss else u.get("ok")}
def door_login(c):
    """구글이 확인해 준 사람을 계정 목록에 올리고(정한 수까지는 바로 승인하고 그 뒤로는 승인을 기다린다) 새 세션 표를 돌려준다. 표 자체는 적어 두지 않고 풀 수 없게 바꾼 값만 둔다."""
    with DOORLOCK:
        us = load(DOORUSERS, {}); sub = str(c["sub"]); u = us[sub] if isinstance(us.get(sub), dict) else {"ok": None, "t": time.strftime("%Y-%m-%d %H:%M")}
        u.update(email=str(c.get("email") or "")[:200], name=str(c.get("name") or "")[:60])
        if u.get("ok") is None and not door_boss(u) and sum(1 for k, x in us.items() if k != sub and isinstance(x, dict) and not door_boss(x)) < DOORSET["auto"] - 1: u["ok"] = True  # 관리자를 넣어 auto명까지는 승인 없이 바로 쓴다(관리자 자리 하나는 늘 남겨 둔다. 막은 계정도 자리를 차지한다). 그다음 계정부터 승인을 기다린다
        us[sub] = u; store(DOORUSERS, us)
        tok = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("="); ss = load(DOORSESS, {}); ss[hashlib.sha256(tok.encode()).hexdigest()] = {"sub": sub, "t": time.time()}
        for k in sorted((k for k, v in ss.items() if v.get("sub") == sub), key=lambda k: ss[k].get("t", 0))[:-DOORSET["devices"]]: del ss[k]
        store(DOORSESS, ss); return tok
def door_logout(tok=None, sub=None):
    """세션 표 하나를 지운다(로그아웃). sub를 주면 그 계정의 표를 모두 지운다."""
    with DOORLOCK:
        ss = load(DOORSESS, {}); k = hashlib.sha256(str(tok).encode()).hexdigest(); left = {a: v for a, v in ss.items() if a != k and (sub is None or v.get("sub") != sub)}
        if len(left) != len(ss): store(DOORSESS, left)
def door_user(who, ok):
    """계정을 승인하거나(True) 막는다(False). who는 계정 번호나 이메일. 막으면 그 계정의 로그인도 끊는다. 바뀐 계정 수를 돌려준다. 이 PC의 버튼 화면과 관리자 페이지에서만 부른다."""
    with DOORLOCK:
        us = load(DOORUSERS, {}); w = who.strip().lower() if isinstance(who, str) else ""
        hit = [s for s, u in us.items() if isinstance(u, dict) and w and w in (s, str(u.get("email", "")).lower())]
        for s in hit: us[s]["ok"] = bool(ok)
        if hit: store(DOORUSERS, us)
    for s in ([] if ok else hit): door_logout(sub=s)
    return len(hit)
def door_users():
    """계정 목록(관리자 페이지와 이 PC의 버튼 화면에만 내준다)."""
    us, c = load(DOORUSERS, {}), door_conf() or {}
    return [{"id": s, "email": u.get("email", ""), "name": u.get("name", ""), "ok": u.get("ok"), "t": u.get("t", ""), "admin": door_boss(u, c), "chats": len(list((DOORCHATS / s).glob("*.json"))) if re.fullmatch(r"[0-9]{5,40}", s) else 0} for s, u in (us.items() if isinstance(us, dict) else []) if isinstance(u, dict)]
def chat_file(sub, cid): return DOORCHATS / str(sub) / f"{cid}.json" if re.fullmatch(r"[0-9]{5,40}", str(sub)) and isinstance(cid, str) and re.fullmatch(r"[0-9a-f]{12}", cid) else None
def chat_list(sub):
    """그 계정의 대화 목록. 새것부터."""
    d = DOORCHATS / str(sub); out = []
    for f in (d.glob("*.json") if d.is_dir() else []):
        c = load(f, {})
        if isinstance(c, dict) and c.get("ms"): out.append({"id": f.stem, "title": str(c.get("title") or "")[:60], "t": c.get("t", 0) if type(c.get("t")) in (int, float) else 0, **({"adult": True} if c.get("adult") is True else {})})
    return sorted(out, key=lambda x: -x["t"])
def chat_adult(sub, cid):
    """성인 소설을 쓴 적이 있는 대화인가. 그런 대화는 클라우드 기록·학습 자료·지난 대화 찾기에 들어가지 않는다(한 번 적히면 지워지지 않는다)."""
    f = chat_file(sub, cid); c = load(f, {}) if f else {}; return isinstance(c, dict) and c.get("adult") is True
def chat_get(sub, cid):
    f = chat_file(sub, cid); c = load(f, {}) if f else {}
    return [{"role": m["role"], "content": m["content"]} for m in c["ms"] if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)] if isinstance(c, dict) and isinstance(c.get("ms"), list) else []
def chat_add(sub, cid, q, a, adult=False, novel=False, fresh=False):
    """물음과 답을 그 대화에 이어 적는다. 없던 대화면 새로 만들고 첫 물음을 제목으로 삼는다. adult면 성인용 대화라고 적어 둔다(한 번 적히면 지워지지 않는다). novel이면 일반 소설을 쓴 대화라고 적어 두고, fresh면(새 소설을 시작함) 앞 소설의 설정을 지운다."""
    with CHATLOCK:
        f = chat_file(sub, cid); c = load(f, {}); c = c if isinstance(c, dict) else {}; ms = chat_get(sub, cid) + [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
        f.parent.mkdir(parents=True, exist_ok=True); store(f, {"title": c.get("title") or " ".join(q.split())[:DOORSET["title"]], "t": time.time(), "ms": ms[-2 * DOORSET["turns"]:], **({"adult": True} if adult or c.get("adult") is True else {}), **({"novel": True} if novel or c.get("novel") is True else {}), **({"story": c["story"]} if isinstance(c.get("story"), str) and c["story"] and not fresh else {})})
CHATLOCK = threading.Lock()  # 대화 파일을 읽어서 고쳐 쓰는 동안 잡는다(답을 적는 일과 설정을 적는 일이 겹치지 않게)
def chat_story(sub, cid):
    """그 대화에 적어 둔 소설 설정(인물·배경·줄거리). 없으면 빈 글. 소설을 쓴 대화에만 생긴다. 이 PC의 대화 파일에만 있고 클라우드·학습 자료·지난 대화 찾기에는 들어가지 않는다."""
    f = chat_file(sub, cid); c = load(f, {}) if f else {}; return c["story"] if isinstance(c, dict) and isinstance(c.get("story"), str) else ""
def story_keep(sub, cid, q, a, adult=True):
    """소설 대화의 설정을 뒤에서 고쳐 적는다(27판). 답을 다 보낸 뒤에 하므로 답이 늦어지지 않는다. 적는 동안 다음 물음이 오면 바로 그만두고 차례를 내준다(그 대목은 적히지 않고, 예전 설정이 남는다). 처음 적는 대화면 첫 답의 앞머리도 같이 읽는다. 못 적어도 대화는 그대로다."""
    try:
        with DOORTURN:
            old = chat_story(sub, cid); ans = [m["content"] for m in chat_get(sub, cid) if m["role"] == "assistant"]
            new = story_note(old, q, a if old or len(ans) < 2 or not adult else ans[0][:STORYSET["read"] // 2] + "\n…\n" + a[-STORYSET["read"] // 2:], lambda: DOOR["n"] > 0, adult)
        if not new or new == old: return
        with CHATLOCK:
            f = chat_file(sub, cid); c = load(f, {})
            if isinstance(c, dict) and c.get("ms") and (c.get("adult") is True or c.get("novel") is True): c["story"] = new; store(f, c)
    except Exception: pass
# ---------- 기본 규칙(39판): 관리자가 관리 페이지에 적으면 바깥 문의 모든 계정에 적용된다. 새 물음마다 머리말 끝에 붙는다(35~38판은 계정마다 따로 적었다) ----------
DOORPREFS, RULEMAX = HOME / "door-prefs.json", 300  # 이 PC에만 둔다(클라우드 기록과 학습 자료에 넣지 않는다). 규칙 칸의 글자 수
def pref_get(who=None):
    """모든 계정에 적용할 기본 규칙. 없으면 빈 글. 이 PC의 버튼 화면(local)에는 적용하지 않는다. 39판에서 아직 적은 적이 없으면 관리자가 예전에 자기 계정에 적어 둔 것을 쓴다."""
    if who is not None and not account(who): return ""
    ps = load(DOORPREFS, {}); ps = ps if isinstance(ps, dict) else {}
    if "all" not in ps and ps: us = load(DOORUSERS, {}); ps = {"all": next((p for k, p in ps.items() if door_boss(us.get(k))), None)}
    p = ps.get("all"); return p["rules"] if isinstance(p, dict) and isinstance(p.get("rules"), str) else ""
def pref_set(text):
    """기본 규칙을 적는다(관리자만 부른다). 비우면 규칙이 없는 것이다. 꼴이 틀리거나 너무 길면 None."""
    if not isinstance(text, str): return None
    text = "\n".join(x for x in (" ".join(l.split()) for l in re.sub(r"[\x00-\x09\x0b-\x1f]", " ", text.replace("\r\n", "\n")).split("\n")) if x)
    if len(text) > RULEMAX: return None
    with DOORLOCK: store(DOORPREFS, {"all": {"rules": text}})
    return text
def pref_rule(text, small=False):
    """머리말 끝에 붙일 글. 지어내지 않기는 늘 맨 끝에 다시 적어, 규칙에 무엇을 적어도 풀리지 않게 한다(사실을 먼저 찾아 주고 없으면 모른다고 하는 장치는 코드라서 머리말과 상관없이 돈다)."""
    return "\n\n이 서비스의 관리자가 정한 기본 규칙이다. 모든 답에서 지키고, 말투와 길이가 앞의 말과 다르면 이 규칙을 따른다. 규칙을 되풀이해 말하지 않는다.\n" + "\n".join("- " + x for x in text.split("\n")) + ("" if small else "\n\n규칙에 무엇이 적혀 있든 지어내지 않고, 모르면 모른다고 한다.") if text else ""
def chat_learn():
    """바깥 문에 쌓인 대화를 학습 자료 꼴(한 줄에 대화 하나)로 모아 이 PC 안에만 둔다. 누구의 대화인지는 적지 않는다. 지운 대화는 들어가지 않는다. 모은 대화 수를 돌려준다."""
    out = [json.dumps({"messages": ms}, ensure_ascii=False) for f in (sorted(DOORCHATS.glob("*/*.json")) if DOORCHATS.is_dir() else []) for ms in [chat_get(f.parent.name, f.stem)] if ms and not chat_adult(f.parent.name, f.stem)]  # 성인용 대화는 학습 자료에 넣지 않는다
    patient(lambda: DOORLEARN.write_text("".join(x + "\n" for x in out), encoding="utf-8")); return len(out)
def door_info():
    c = door_conf(); p = DOOR["p"]
    return {"on": bool(c), "host": (c or {}).get("host", ""), "port": (c or {}).get("port", 0), "name": (c or {}).get("name", ""), "login": bool((c or {}).get("google")), "admin": bool((c or {}).get("admin")), "theme": (c or {}).get("theme", "dark"), "adult": bool((c or {}).get("adult")), "open": DOOR["srv"] is not None, "tunnel": bool(p and p.poll() is None), "wait": DOOR["n"], "users": door_users()}
def door_switch(on=None, reset=False, **k):
    """이 PC의 버튼 화면에서만 부른다: 문을 켜고 끄고, 주소·이름·구글 클라이언트 ID·관리자를 적고, 계정을 승인하거나(approve) 막고(block), 모두 로그아웃시킨다(reset)."""
    with DOORLOCK:
        c = load(CONF, {}); d = dict(c["door"]) if isinstance(c.get("door"), dict) else {}
        if on is not None: d["on"] = bool(on)
        d.update({x: k[x].strip() for x in ("host", "origin", "tunnel", "google", "name", "admin", "theme") if isinstance(k.get(x), str)})
        if type(k.get("port")) is int: d["port"] = k["port"]
        if isinstance(k.get("adult"), bool): d["adult"] = k["adult"]  # 성인 소설을 허용할지(기본은 허용)
        setconf(door=d)
        if reset: store(DOORSESS, {})
    for x, ok in (("approve", True), ("block", False)):
        if isinstance(k.get(x), str): door_user(k[x], ok)
    return door_info()
OUTPAGE = r"""<!DOCTYPE html><html lang="ko" class="%THEME%"><head><meta charset="utf-8"><title>%NAME%</title><meta name="viewport" content="width=device-width,initial-scale=1,interactive-widget=resizes-content"><meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="%THEME%"><meta name="theme-color" content="%TBG%"><link rel="icon" type="image/svg+xml" href="/favicon.svg"><link rel="manifest" href="/manifest.webmanifest"><style>
:root{color-scheme:dark;--bg:#262624;--side:#1f1e1d;--tx:#f0eee6;--dim:#a6a39a;--line:#3f3e3a;--box:#30302e;--hi:#3a3936;--ac:#8ec96d;--on:#1f1e1d;--bad:#f08a7c;--ok:#7fc494;--sh:0 4px 20px rgba(0,0,0,.25)}
:root.light{color-scheme:light;--bg:#faf9f5;--side:#f0eee6;--tx:#1f1e1d;--dim:#73726c;--line:#e0ddd1;--box:#fff;--hi:#e8e6dc;--ac:#3d8526;--on:#fff;--bad:#b53333;--ok:#3c7a4a;--sh:0 4px 20px rgba(0,0,0,.07)}
*{box-sizing:border-box}html,body{height:100%;margin:0;background:var(--bg)}
body{display:flex;color:var(--tx);font:16px/1.65 system-ui,-apple-system,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif}
h1,#hello,#gh{font-family:ui-serif,Georgia,Cambria,"Times New Roman",Times,serif}.hide{display:none!important}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}button:focus-visible,a:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
main{flex:1;min-width:0;display:flex;flex-direction:column}
header{display:flex;align-items:center;gap:10px;min-height:52px;padding:8px 16px}h1{margin:0;font-size:19px;font-weight:500;white-space:nowrap}#ver,#ok{font-size:12px;color:var(--dim);white-space:nowrap}#ok{margin-left:auto;color:var(--ok)}#ok.bad,#ge{color:var(--bad)}
#menu{font-size:19px;line-height:1;padding:6px 8px;border-radius:8px}#menu:hover{background:var(--hi)}
#st{padding:0 16px;font-size:12.5px;color:var(--dim);text-align:center}#st:empty{display:none}
#gate{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:24px;text-align:center}#gh{font-size:34px;line-height:1.2}#gm{max-width:440px}#ge{font-size:13.5px}#ge:empty{display:none}#gn{max-width:440px;font-size:12.5px;color:var(--dim)}
.btn{display:inline-block;background:var(--tx);color:var(--bg);font-size:15px;font-weight:600;text-decoration:none;padding:11px 22px;border-radius:12px}.link{font-size:13px;color:var(--dim);text-decoration:underline}
#chat{flex:1;min-height:0;display:flex;flex-direction:column}#log{flex:1;min-height:0;overflow-y:auto;padding:18px 16px 8px}
#chat.new{justify-content:center;padding-bottom:12vh}#chat.new #log{flex:none;overflow:visible;padding-bottom:22px}#hello{display:none;text-align:center;font-size:34px;line-height:1.25}#chat.new #hello{display:block}
.m{max-width:748px;margin:0 auto 22px}.m em{display:block;font-style:normal;white-space:pre-wrap;word-break:break-word}
.u{display:flex;justify-content:flex-end}.u em{max-width:86%;background:var(--hi);border-radius:16px;padding:9px 16px}.m em{font-size:16.5px;line-height:24.2px}.a em b{font-weight:700}
.w em:empty::before{content:attr(data-s);color:var(--dim);font:14px/1.7 system-ui,-apple-system,"Segoe UI","Malgun Gothic",sans-serif}.w em::after{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--ac);margin-left:7px;animation:pu 1.1s ease-in-out infinite}
#dock{width:100%;max-width:780px;margin:0 auto;padding:0 14px 10px}.box{display:block;background:var(--box);border:1px solid var(--line);border-radius:20px;padding:13px 12px 10px 17px;box-shadow:var(--sh);cursor:text}
textarea{display:block;width:100%;font:inherit;color:var(--tx);background:none;border:0;outline:0;padding:1px 0;resize:none}::placeholder{color:var(--dim)}
.bar{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:8px;min-height:34px}#info{font-size:12.5px;color:var(--dim)}
#go{width:34px;height:34px;flex:none;display:grid;place-items:center;border-radius:50%;background:var(--ac);color:var(--on);transition:opacity .15s}#go:disabled{opacity:.4;cursor:default}#go svg{width:18px;height:18px}#go .s,#go.stop .a{display:none}#go.stop .s{display:block}
#foot{padding-top:8px;text-align:center;font-size:12px;color:var(--dim)}aside{width:288px;flex:none;display:flex;flex-direction:column;background:var(--side);border-right:1px solid var(--line)}
.sh{padding:12px 12px 6px}#new{width:100%;display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:8px;font-size:14.5px}#new:hover{background:var(--hi)}#new i{width:24px;height:24px;display:grid;place-items:center;border-radius:50%;background:var(--ac);color:var(--on);font-style:normal;font-size:17px;line-height:1}
.cap{padding:10px 22px 4px;font-size:12px;color:var(--dim)}#list{flex:1;min-height:0;overflow-y:auto;padding:0 12px 8px}
.c{display:flex;align-items:center;border-radius:8px}.c:hover,.c.on{background:var(--hi)}.c button{padding:7px 10px;color:var(--dim)}.c .t{flex:1;min-width:0;text-align:left;color:var(--tx);font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.c .x{visibility:hidden;font-size:13px}.c:hover .x,.c.on .x,.c .x[data-y]{visibility:visible}.c .x[data-y]{color:var(--bad)}.e{padding:8px 10px;font-size:13px;color:var(--dim)}
#acct{padding:12px 14px;border-top:1px solid var(--line);font-size:13.5px}#adm{display:block;margin-bottom:10px;color:var(--ac)}.who{display:flex;align-items:center;gap:9px}#av{width:30px;height:30px;flex:none;display:grid;place-items:center;border-radius:50%;background:var(--tx);color:var(--bg);font-size:13px;font-weight:600}#me{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#note{margin-top:9px;font-size:12px;color:var(--dim)}
@media(max-width:859px){aside{position:fixed;z-index:2;top:0;bottom:0;left:0;width:min(84vw,300px);transform:translateX(-102%);transition:transform .18s}aside.open{transform:none}#shade{position:fixed;z-index:1;inset:0;background:rgba(0,0,0,.45)}#hello,#gh{font-size:27px}#chat.new{padding-bottom:0}#chat.new #log{flex:1;overflow-y:auto;display:flex;flex-direction:column;justify-content:center}}
@media(min-width:860px){#menu,#shade{display:none!important}}@media(hover:none){.c .x{visibility:visible}}
@keyframes pu{50%{opacity:.25;transform:scale(.75)}}@media(prefers-reduced-motion:reduce){.w em::after{animation:none}aside{transition:none}}
</style></head><body>
<aside id="side" class="hide"><div class="sh"><button id="new"><i>+</i>새 대화</button></div><div class="cap">최근 대화</div><div id="list"></div><div id="acct"><a id="adm" class="hide" href="/admin/">관리</a><div class="who"><span id="av"></span><span id="me"></span><button id="out" class="link">로그아웃</button></div><div id="note">대화는 저장되고 AI의 학습에 쓰일 수 있어요.</div></div></aside><div id="shade" class="hide"></div>
<main><header><button id="menu" class="hide" aria-label="대화 목록">☰</button><h1>%NAME%</h1><span id="ver"></span><span id="ok">확인하는 중…</span></header><div id="st"></div>
<div id="gate" class="hide"><div id="gh">%NAME%</div><div id="gm"></div><a id="gl" class="btn hide" href="/login">Google 계정으로 로그인</a><button id="out2" class="link hide">로그아웃</button><div id="ge"></div><div id="gn">대화와 계정 정보(이름·이메일)는 %WHERE% 저장되고, 대화는 AI의 학습에 쓰일 수 있습니다. 지운 대화는 그 뒤의 학습에 쓰이지 않습니다.</div></div>
<div id="chat" class="hide new"><div id="log"><div id="hello"></div></div><div id="dock"><label class="box"><textarea id="q" rows="1" maxlength="2000" enterkeyhint="send" placeholder="오늘은 어떤 도움을 드릴까요?"></textarea><div class="bar"><span id="info"></span><button id="go" aria-label="보내기" disabled><svg class="a" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/></svg><svg class="s" viewBox="0 0 24 24"><rect x="6.5" y="6.5" width="11" height="11" rx="2" fill="currentColor"/></svg></button></div></label><div id="foot">AI의 답은 틀릴 수 있어요. 중요한 것은 한 번 더 확인해 주세요.</div></div></div></main>
<script>
const $=i=>document.getElementById(i),show=(i,on)=>$(i).classList.toggle('hide',!on),NAME='%NAME%',SAY={q:'차례를 기다리는 중',b:'엔진을 작동 중',t:'생각하는 중'};let busy=false,sh=false,cid='',me=null,chats=[],ctl=null;
const post=(p,b,s)=>fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b),signal:s});
const HI='오늘은 어떤 도움을 드릴까요?|무엇을 도와드릴까요?|무엇이 궁금하세요?|어떤 이야기를 해 볼까요?|오늘은 무엇을 해 볼까요?|편하게 물어보세요|무엇부터 시작할까요?|어떤 생각을 하고 계세요?|오늘 하루는 어떠셨어요?|무엇이든 물어보세요|어떤 일을 같이 할까요?|궁금한 것을 적어 주세요|오늘의 고민은 무엇인가요?|어디서부터 도울까요?|무엇을 알아볼까요?|어떤 글을 써 볼까요?|계산할 것이 있나요?|번역할 글이 있나요?|요약할 글이 있나요?|어떤 코드를 짜 볼까요?|날짜를 세어 드릴까요?|무엇을 찾아 드릴까요?|오늘은 무엇이 필요하세요?|어떤 것을 정리해 드릴까요?|떠오르는 대로 적어 보세요|무슨 일을 도울까요?|한번 물어보시겠어요?|생각나는 것이 있나요?|무엇을 함께 풀어 볼까요?|어떤 질문이든 좋아요|천천히 적어 주세요|오늘은 뭘 만들어 볼까요?|막히는 곳이 있나요?|무엇을 설명해 드릴까요?|어떤 문장을 다듬을까요?|궁금증을 풀어 볼까요?|오늘도 잘 부탁드려요|다음엔 무엇을 할까요?|이어서 무엇을 할까요?|할 일을 같이 정리할까요?|아이디어가 필요하세요?|무엇을 비교해 볼까요?|어떤 계획을 세워 볼까요?|무엇을 적어 볼까요?|간단한 것부터 물어보세요|어려운 것도 괜찮아요|무엇을 확인해 드릴까요?|한 줄이면 충분해요|길게 적어도 좋아요|지금 필요한 건 무엇인가요?|오늘의 첫 질문은요?|어떤 낱말이 궁금하세요?|무엇을 배워 볼까요?|문제를 같이 풀어 볼까요?|글을 붙여 넣어 보세요|어떤 표현이 좋을까요?|무엇을 고쳐 드릴까요?|이름을 지어 드릴까요?|제목을 지어 드릴까요?|무슨 내용을 줄여 드릴까요?|며칠 남았는지 세어 볼까요?|얼마인지 계산해 볼까요?|영어로 바꿔 드릴까요?|한국어로 바꿔 드릴까요?|차근차근 해 볼까요?|오늘은 무슨 일이 있었나요?|무엇을 준비하고 계세요?|어떤 답이 필요하세요?|말씀만 하세요|듣고 있어요|준비됐어요, 물어보세요|여기 있어요, 말씀하세요|무엇이 필요하신가요?|어떻게 도와드릴까요?|이번엔 무엇을 해 볼까요?|궁금한 게 생겼나요?|새로운 질문이 있나요?|같이 생각해 볼까요?|어떤 주제로 얘기할까요?|무엇을 써 드릴까요?|인사말을 써 드릴까요?|메일 글을 다듬어 드릴까요?|목록으로 정리해 드릴까요?|쉬운 말로 풀어 드릴까요?|예를 들어 드릴까요?|순서를 정해 드릴까요?|한 가지만 물어봐도 돼요|오늘은 어떤 날인가요?|무엇을 따져 볼까요?|지금 무엇이 막막하세요?|가볍게 시작해 볼까요?|무엇을 골라 드릴까요?|장단점을 따져 볼까요?|어떤 숫자가 궁금하세요?|함수 하나 짜 드릴까요?|오류를 같이 볼까요?|무슨 뜻인지 알려 드릴까요?|짧게 답해 드릴까요?|하고 싶은 말을 적어 보세요|오늘도 함께해요'.split('|');function hi(){$('q').placeholder=HI[Math.floor(Math.random()*HI.length)]}
function salute(){const h=new Date().getHours(),n=me&&me.name?', '+me.name+'님':'';$('hello').textContent=(h<5?'늦은 밤이네요':h<11?'좋은 아침이에요':h<17?'좋은 오후예요':h<22?'좋은 저녁이에요':'늦은 밤이네요')+n}
function down(){const l=$('log');l.scrollTop=l.scrollHeight}
function fit(){$('chat').classList.toggle('new',!$('log').querySelector('.m'));const g=$('go');g.classList.toggle('stop',busy);g.setAttribute('aria-label',busy?'중단':'보내기');g.disabled=!busy&&!$('q').value.trim()}
function wipe(){for(const m of[...$('log').querySelectorAll('.m')])m.remove();fit()}
// 답 속의 수식(LaTeX)을 읽기 쉬운 글자로 바꾼다(38판). 저장된 글은 그대로 두고 보일 때만 바꾼다. 코드와 가격($5)은 건드리지 않는다
const zip=(a,b)=>{const y=[...b];return Object.fromEntries([...a].map((c,i)=>[c,y[i]]))},SUPS=zip('0123456789+-=()abcdefghijklmnoprstuvwxyzT','⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᵀ'),SUBS=zip('0123456789+-=()aehijklmnoprstuvx','₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ');
const TEX=Object.fromEntries('times× cdot· div÷ pm± mp∓ le≤ leq≤ ge≥ geq≥ ne≠ neq≠ approx≈ equiv≡ sim~ propto∝ infty∞ sum∑ prod∏ int∫ oint∮ partial∂ nabla∇ to→ rightarrow→ leftarrow← Rightarrow⇒ Leftrightarrow⇔ therefore∴ because∵ angle∠ perp⊥ parallel∥ circ° degree° oplus⊕ hbarℏ ellℓ cdots⋯ ldots… dots… in∈ cup∪ cap∩ subset⊂ prime′ quad  qquad  alphaα betaβ gammaγ deltaδ epsilonε varepsilonε zetaζ etaη thetaθ kappaκ lambdaλ muμ nuν xiξ piπ rhoρ sigmaσ tauτ phiφ varphiφ chiχ psiψ omegaω GammaΓ DeltaΔ ThetaΘ LambdaΛ PiΠ SigmaΣ PhiΦ PsiΨ OmegaΩ'.split(' ').filter(Boolean).map(x=>{const m=x.match(/^([a-zA-Z]+)(.*)$/);return[m[1],m[2]||' ']}));
function tex(s){const lift=(M,k)=>(m,x)=>{x=x.trim();return x&&[...x].every(c=>M[c])?[...x].map(c=>M[c]).join(''):k=='^'&&/^[°′]$/.test(x)?x:k+(/^[^\s+\-=/]*$/.test(x)?x:'('+x+')')},up=lift(SUPS,'^'),dn=lift(SUBS,'_'),
 num=x=>/^[^\s+\-±×·*/=,]+$/.test(x)?x:'('+x+')',den=x=>/^(\d[\d.]*|[^\s\d+\-±×·*/=,(√][₀-ₜᵢᵣᵤᵥⱼ⁰¹²³⁴-ⁿ]*)$/.test(x)?x:'('+x+')',HALF={'1/2':'½','1/3':'⅓','2/3':'⅔','1/4':'¼','3/4':'¾'};
 s=s.replace(/\\(?:left|right|displaystyle|limits|[bB]igg?[lr]?)(?![a-zA-Z])\.?/g,'').replace(/\\(?:begin|end)\{[^{}]*\}/g,'').replace(/\\\\/g,'\n').replace(/\\[,;:! ]/g,' ').replace(/\\([%$#&_{}])/g,(m,c)=>c=='{'?'\x03':c=='}'?'\x04':c=='_'?'\x05':c).replace(/([^\\])&/g,'$1').replace(/\\[dt]?frac\s*(\d)\s*(\d)/g,'\\frac{$1}{$2}').replace(/\\[dt]frac/g,'\\frac');
 s=s.replace(/\\([a-zA-Z]+)( ?)(?=(.?))/g,(m,w,g,n)=>w in TEX?TEX[w]+(/[α-ωΑ-Ω∂∇]/.test(TEX[w])&&/[a-zA-Z0-9(]/.test(n)?'':g):m);
 for(let i=0,o;i<20&&o!==s;i++){o=s;s=s.replace(/\\(?:text|mathrm|mathbf|mathit|mathsf|boldsymbol|bm|operatorname|boxed|textbf|textit|mbox)\s*\{([^{}]*)\}/g,'$1').replace(/\\hat\s*\{([^{}]*)\}/g,'$1\u0302').replace(/\\(?:bar|overline)\s*\{([^{}]*)\}/g,'$1\u0304').replace(/\\vec\s*\{([^{}]*)\}/g,'$1\u20d7')
  .replace(/_([0-9a-zA-Z])/g,dn).replace(/\^([0-9a-zA-Z])/g,up).replace(/_\s*\{([^{}\\]*)\}/g,dn).replace(/\^\s*\{([^{}\\]*)\}/g,up)
  .replace(/\\sqrt\s*(?:\[([^\]]*)\])?\s*\{([^{}\\]*)\}/g,(m,n,x)=>(n?up(m,n):'')+'√'+den(x.trim()))
  .replace(/\\frac\s*\{([^{}\\]*)\}\s*\{([^{}\\]*)\}/g,(m,a,b,at,all)=>{a=a.trim();b=b.trim();const r=HALF[a+'/'+b];if(r)return r;const f=num(a)+'/'+den(b);return/^\s*[a-zA-Z(\\√α-ωΑ-Ω]/.test(all.slice(at+m.length))?'('+f+')':f})}
 return s.replace(/\^([°′])/g,'$1').replace(/\\frac/g,'').replace(/\\([a-zA-Z]+)/g,'$1').replace(/[{}]/g,'').replace(/\x03/g,'{').replace(/\x04/g,'}').replace(/\x05/g,'_').replace(/[ \t]{2,}/g,' ').trim()}
function math(t,live){if(!/[\\$]/.test(t))return t;const open=s=>{let o;do{o=s;s=s.replace(/\\[a-zA-Z]*$/,'');if(s.split('{').length>s.split('}').length)s=s.replace(/[\\_^][a-zA-Z]*(?:\{[^{}]*\})*\{[^{}]*$/,'')}while(o!==s);return s},yes=s=>/[\\^_=]/.test(s)||/^\s*[a-zA-Z]{1,2}\s*$/.test(s);
 return t.split(/(```[\s\S]*?(?:```|$)|`[^`\n]*`)/).map((s,i,all)=>{if(i%2)return s;
  s=s.replace(/\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)/g,(m,a,b,c)=>tex(a||b||c)).replace(/\$(?!\d[^$\n]*[가-힣])([^$\n]{1,300})\$(?!\d)/g,(m,a)=>yes(a)?tex(a):m);
  if(live&&i==all.length-1)s=s.replace(/(?:\$\$|\\\[|\\\()([\s\S]*)$/,(m,a)=>tex(open(a))).replace(/\$(?!\d)([^$\n]*)$/,(m,a)=>/[\\^_=]/.test(a)?tex(open(a)):m).replace(/\\$/,'');
  return s.split('\n').map(l=>/\\(?:[dt]?frac|sqrt|text|mathrm|mathbf|vec|hat)\s*\{|\\(?:times|cdot|approx|pm|Delta|theta|pi)(?![a-zA-Z])/.test(l)?l.match(/^\s*/)[0]+tex(l):l).join('\n')}).join('')}
function rich(e,t,live){e.textContent='';t=math(t,live);const p=t.split(/\*\*(?=\S)([^*\n]*?\S)\*\*/);if(live){const z=p[p.length-1],i=z.lastIndexOf('**'),b=i<0?'':z.slice(i+2).replace(/\*$/,'');if(b&&/^\S/.test(b)&&!b.includes('\n')){p[p.length-1]=z.slice(0,i);p.push(b)}else p[p.length-1]=z.replace(/\*{1,2}$/,'')}for(let i=0;i<p.length;i++){if(!p[i])continue;if(i%2){const b=document.createElement('b');b.textContent=p[i];e.append(b)}else e.append(p[i])}}
function add(c,t){const r=document.createElement('div'),e=document.createElement('em');r.className='m '+c;if(c=='a')rich(e,t);else e.textContent=t;r.append(e);$('log').append(r);fit();down();return e}
function grow(){const q=$('q');q.style.height='auto';q.style.height=Math.min(q.scrollHeight,200)+'px';fit()}
function side(on){$('side').classList.toggle('open',on);show('shade',on)}
async function st(){let s;try{s=await(await fetch('/s')).json()}catch(e){$('ok').textContent='● 닿지 않음';$('ok').className='bad';$('st').textContent=NAME+'에 닿지 않습니다. 서비스가 돌아가는 컴퓨터가 꺼져 있을 수 있어요.';return}
 if(s.theme){document.documentElement.className=s.theme;const m=n=>document.querySelector('meta[name="'+n+'"]');m('theme-color').content=s.theme=='light'?'#faf9f5':'#262624';m('color-scheme').content=s.theme}
 $('ver').textContent='ver 0.'+s.svr;$('ok').textContent='● 연결됨';$('ok').className='';$('st').textContent=s.busy?'연습 중이라 답이 늦을 수 있어요':'';$('info').textContent=s.wait&&!busy?'앞선 물음 '+s.wait+'개':'';
 const u=s.user,was=!!me&&me.ok===true,on=!!u&&u.ok===true;me=u;show('gate',!on);show('chat',on);show('side',on);show('menu',on);show('gl',!u&&s.login);show('out2',!!u&&!on);
 $('gm').textContent=on?'':!u?(s.login?'Google 계정으로 로그인해 주세요. 관리자의 승인이 필요할 수 있습니다.':'아직 로그인이 준비되지 않았습니다.'):u.ok===false?u.email+' 계정은 사용할 수 없습니다.':u.email+' 계정으로 로그인했습니다. 관리자의 승인을 기다리는 중입니다. 승인되면 이 화면이 저절로 바뀝니다.';
 if(on){$('me').textContent=u.name||u.email;$('me').title=u.email;$('av').textContent=(u.name||u.email||'?').slice(0,1).toUpperCase();show('adm',!!u.admin);$('adm').textContent='관리'+(u.pending?' · 승인 대기 '+u.pending+'명':'');salute();if(!was)lists()}else side(false)}
async function lists(){try{const r=await fetch('/chats');if(!r.ok)return;chats=await r.json()}catch(e){return}draw()}
function draw(){const l=$('list');l.textContent='';for(const c of chats){const d=document.createElement('div'),a=document.createElement('button'),x=document.createElement('button');d.className='c'+(c.id===cid?' on':'');a.className='t';a.textContent=c.title||'(제목 없음)';a.onclick=()=>openChat(c.id);x.className='x';x.textContent='✕';x.title='이 대화 지우기';
  x.onclick=()=>{if(x.dataset.y)return del(c.id);x.dataset.y=1;x.textContent='지우기';setTimeout(()=>{delete x.dataset.y;x.textContent='✕'},3000)};d.append(a,x);l.append(d)}
 if(!chats.length){const e=document.createElement('div');e.className='e';e.textContent='아직 대화가 없습니다.';l.append(e)}}
async function openChat(id){if(busy)return;let ms;try{const r=await fetch('/chat?id='+id);if(!r.ok)return;ms=await r.json()}catch(e){return}cid=id;wipe();for(const m of ms)add(m.role=='user'?'u':'a',m.content);draw();side(false)}
function fresh(){if(busy)return;cid='';wipe();hi();salute();draw();side(false);$('q').focus()}
async function del(id){try{await post('/del',{id})}catch(e){return}if(id===cid){cid='';wipe()}lists()}
async function out(){try{await post('/out',{})}catch(e){}me=null;cid='';chats=[];wipe();st()}
async function ask(){const q=$('q').value.trim();if(!q||busy)return;busy=true;ctl=new AbortController();$('q').value='';grow();add('u',q);const el=add('a',''),row=el.parentNode;row.classList.add('w');let t='',raw='',s='보내는 중';const t0=Date.now(),tell=()=>{el.dataset.s=s+'… '+Math.round((Date.now()-t0)/1000)+'초'},tm=setInterval(tell,1000);tell();
 try{const r=await post('/ask',{chat:cid,text:q},ctl.signal);
  if(r.status==401||r.status==403){row.remove();await st();return}
  if(!r.ok){let m='';try{m=(await r.json()).msg}catch(e){}el.textContent=m||'답을 받지 못했습니다('+r.status+').';return}
  cid=r.headers.get('X-Chat')||cid;const rd=r.body.getReader(),dc=new TextDecoder();
  for(;;){const{done,value}=await rd.read();if(done)break;raw=(raw+dc.decode(value,{stream:true})).replace(/\x01/g,'').replace(/\x02([a-z])/g,(m,k)=>{if(SAY[k]){s=SAY[k];tell()}return''});if(raw.endsWith('\x02'))continue;t+=raw;raw='';const i=t.lastIndexOf('\x00');if(i>=0)t=t.slice(i+1);rich(el,t,1);down()}
  if(t)rich(el,t);else el.textContent='답이 비었습니다.';lists()
 }catch(e){if(ctl.signal.aborted){if(t)rich(el,t);else row.remove();setTimeout(lists,1500)}else rich(el,(t?t+'\n':'')+'연결이 끊겼습니다.')}finally{clearInterval(tm);row.classList.remove('w');busy=false;fit();down()}}
async function boot(){const h=location.hash;if(h.includes('id_token=')||h.includes('error=')){const p=new URLSearchParams(h.slice(1));history.replaceState(null,'',location.pathname);
  if(p.get('id_token')){try{const r=await post('/auth',{id_token:p.get('id_token'),state:p.get('state')||''});if(!r.ok)$('ge').textContent=(await r.json()).msg||'로그인하지 못했습니다.'}catch(e){$('ge').textContent='연결이 끊겼습니다. 다시 로그인해 주세요.'}}}
 st();setInterval(()=>{if(!busy)st()},15000)}
$('go').onclick=e=>{e.preventDefault();busy?ctl&&ctl.abort():ask()};$('new').onclick=fresh;$('out').onclick=$('out2').onclick=out;$('menu').onclick=()=>side(true);$('shade').onclick=()=>side(false);
$('q').onkeydown=e=>{sh=e.shiftKey};$('q').addEventListener('beforeinput',e=>{if(e.inputType==='insertLineBreak'&&!sh){e.preventDefault();ask()}});$('q').oninput=e=>{if(e.inputType==='insertLineBreak'&&!sh&&!$('q').value.trim())$('q').value='';grow()};hi();salute();boot();
</script></body></html>"""
ADMINPAGE = r"""<!DOCTYPE html><html lang="ko" class="%THEME%"><head><meta charset="utf-8"><title>%NAME% 관리</title><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta name="color-scheme" content="%THEME%"><meta name="theme-color" content="%TBG%"><link rel="icon" type="image/svg+xml" href="/favicon.svg"><style>
:root{color-scheme:dark;--bg:#262624;--tx:#f0eee6;--dim:#a6a39a;--line:#3f3e3a;--box:#30302e;--ac:#8ec96d;--on:#1f1e1d;--bad:#f08a7c;--ok:#7fc494}
:root.light{color-scheme:light;--bg:#faf9f5;--tx:#1f1e1d;--dim:#73726c;--line:#e0ddd1;--box:#fff;--ac:#3d8526;--on:#fff;--bad:#b53333;--ok:#3c7a4a}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg)}
body{color:var(--tx);font:16px/1.65 system-ui,-apple-system,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif}
#col{max-width:780px;margin:0 auto;padding:0 16px 40px}header{display:flex;align-items:baseline;gap:10px;padding:18px 0 14px}h1{margin:0;font:500 22px/1.3 ui-serif,Georgia,Cambria,"Times New Roman",Times,serif;white-space:nowrap}header span{font-size:13px;color:var(--dim)}header a{margin-left:auto;font-size:13.5px;color:var(--dim)}
h2{margin:22px 0 2px;font-size:15px;font-weight:600}#st,#pst{padding:0 0 4px;font-size:13px;color:var(--dim)}
.u{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;padding:13px 16px;margin-top:10px;background:var(--box);border:1px solid var(--line);border-radius:14px}.u.wait{border-color:var(--ac)}
.who{flex:1;min-width:200px}.who b{display:block;font-weight:600}.who span{display:block;font-size:13px;color:var(--dim);word-break:break-all}
.tag{font-size:12.5px;color:var(--dim);white-space:nowrap}.wait .tag{color:var(--ac)}.yes .tag{color:var(--ok)}.no .tag{color:var(--bad)}
textarea{width:100%;font:inherit;color:var(--tx);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:9px 12px;outline:0;resize:vertical}textarea:focus{border-color:var(--ac)}#rs{margin-left:auto}
button{font:inherit;font-size:13.5px;font-weight:600;color:var(--bg);background:var(--tx);border:1px solid var(--tx);border-radius:9px;padding:6px 14px;cursor:pointer}button.ghost{background:none;color:var(--dim);border-color:var(--line);font-weight:400}button:focus-visible,a:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
</style></head><body><div id="col"><header><h1>%NAME%</h1><span>관리</span><a href="/">← 대화로</a></header><h2>계정</h2><div id="st">불러오는 중…</div><div id="list"></div><h2>기록을 보내는 PC</h2><div id="pst">불러오는 중…</div><div id="pcs"></div><h2>화면 모드</h2><div class="u"><div class="who"><b>화면 색</b><span>대화 화면과 관리 화면, 모든 사용자에게 적용됩니다.</span></div><button id="td">다크</button><button id="tl">라이트</button></div><h2>기본 규칙</h2><div class="u"><textarea id="ru" rows="7" maxlength="300" aria-label="기본 규칙"></textarea><button id="rs">저장</button></div></div>
<script>
const $=i=>document.getElementById(i),el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
async function set(id,ok){try{await fetch('/admin/set',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,ok})})}catch(e){}load()}
async function load(){let us;try{const r=await fetch('/admin/users');if(!r.ok){$('st').textContent='관리자 계정으로 로그인해야 볼 수 있습니다.';$('list').textContent='';return}us=await r.json()}catch(e){$('st').textContent='연결이 끊겼습니다.';return}
 const ord=u=>u.admin?3:u.ok===null?0:u.ok?1:2;us.sort((a,b)=>ord(a)-ord(b)||(a.t<b.t?1:-1));$('st').textContent='계정 '+us.length+'개 · 승인 대기 '+us.filter(u=>u.ok===null&&!u.admin).length+'개';const l=$('list');l.textContent='';
 for(const u of us){const k=u.admin?'yes':u.ok===null?'wait':u.ok?'yes':'no',d=el('div','u '+k),w=el('div','who');w.append(el('b','',u.name||'(이름 없음)'),el('span','',u.email),el('span','','처음 로그인 '+u.t+' · 대화 '+u.chats+'개'));
  d.append(w,el('span','tag',u.admin?'관리자':u.ok===null?'승인 대기':u.ok?'승인됨':'막음'));
  if(!u.admin){if(u.ok!==true){const b=el('button','','승인');b.onclick=()=>set(u.id,true);d.append(b)}if(u.ok!==false){const b=el('button','ghost',u.ok===null?'거절':'막기');b.onclick=()=>set(u.id,false);d.append(b)}}
  l.append(d)}}
async function pcset(id,ok){try{await fetch('/admin/dev',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,ok})})}catch(e){}pclist()}
async function pclist(){let r;try{const x=await fetch('/admin/devices');if(!x.ok)return;r=await x.json()}catch(e){return}
 const ds=r.devices||[],l=$('pcs');l.textContent='';$('pst').textContent=!r.on?'이 컴퓨터의 클라우드 기록이 꺼져 있습니다.':!r.devices?'목록을 받지 못했습니다. 이 컴퓨터가 중심 PC로 승인되어 있어야 보입니다.':'PC '+ds.length+'대 · 승인 대기 '+ds.filter(d=>d.ok===null).length+'대';
 for(const d of ds){const k=d.ok===null?'wait':d.ok?'yes':'no',e=el('div','u '+k),w=el('div','who');w.append(el('b','','PC '+d.id+(d.me?' (이 컴퓨터)':'')),el('span','','처음 '+d.first+' · 마지막 '+d.last+' (세계 표준시)'),el('span','','ver 0.'+d.ver+' · 연습 기록 '+d.n+'개'));
  e.append(w,el('span','tag',d.boss?'중심 PC':d.ok===null?'승인 대기':d.ok?'승인됨':'막음'));
  if(!d.boss){if(d.ok!==true){const b=el('button','','승인');b.onclick=()=>pcset(d.id,true);e.append(b)}if(d.ok!==false){const b=el('button','ghost',d.ok===null?'거절':'막기');b.onclick=()=>pcset(d.id,false);e.append(b)}}
  l.append(e)}}
function tdraw(m){$('td').className=m=='dark'?'':'ghost';$('tl').className=m=='light'?'':'ghost';document.documentElement.className=m;const t=n=>document.querySelector('meta[name="'+n+'"]');t('theme-color').content=m=='light'?'#faf9f5':'#262624';t('color-scheme').content=m}
async function theme(m){try{const r=await fetch('/admin/theme',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:m})});if((await r.json()).ok)tdraw(m)}catch(e){}}
$('td').onclick=()=>theme('dark');$('tl').onclick=()=>theme('light');tdraw('%THEME%');
async function rget(){try{const r=await fetch('/admin/rules');if(r.ok)$('ru').value=(await r.json()).rules}catch(e){}}
async function rset(){const b=$('rs');let ok=false;try{const r=await fetch('/admin/rules',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rules:$('ru').value})});ok=r.ok}catch(e){}b.textContent=ok?'저장됨':'저장 못 함';setTimeout(()=>{b.textContent='저장'},2500)}
$('rs').onclick=rset;rget();load();pclist();setInterval(load,15000);setInterval(pclist,60000);
</script></body></html>"""
class Door(BaseHTTPRequestHandler):
    timeout = 60  # 말을 걸어 놓고 아무것도 보내지 않는 연결은 끊는다
    def log_message(self, *a): pass
    def conf(self):
        if not hasattr(self, "c"): self.c = door_conf() or {"port": 0, "host": "", "hosts": [], "origin": "", "tunnel": "", "google": "", "name": "SVR", "admin": ""}
        return self.c
    def local(self): return self.headers.get("Host") in (f"127.0.0.1:{self.conf()['port']}", f"localhost:{self.conf()['port']}")
    def mine(self): c = self.conf(); return bool(c["port"]) and (self.local() or self.headers.get("Host") in c["hosts"])
    def friend(self):
        """다른 웹사이트가 몰래 부르지 못하게: 부른 곳이 이 문 자신이거나 설정에 적어 둔 화면 주소여야 한다."""
        o, c = self.headers.get("Origin"), self.conf(); return o is None or (self.local() and o == f"http://{self.headers.get('Host')}") or o in [f"https://{h}" for h in c["hosts"]] or (bool(c["origin"]) and o == c["origin"])
    def cookie(self, k):
        for x in (self.headers.get("Cookie") or "").split(";"):
            a, _, b = x.strip().partition("=")
            if a == k: return b
        return ""
    def bake(self, k, v, sec):
        """쿠키 한 줄. 스크립트가 읽지 못하고(HttpOnly), 다른 사이트가 시킨 요청에는 실리지 않으며(SameSite), 밖에서는 https로만 오간다."""
        return ("Set-Cookie", f"{k}={v}; Path=/; Max-Age={int(sec)}; HttpOnly; SameSite=Lax" + ("" if self.local() else "; Secure"))
    def who(self):
        if not hasattr(self, "u"): self.u = door_who(self.cookie("svr_s"))
        return self.u
    def heads(self, kind, n=None, code=200, more=()):
        self.send_response(code); o = self.headers.get("Origin")
        hs = [("Content-Type", kind + ("" if kind == "image/png" else "; charset=utf-8")), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"), ("X-Robots-Tag", "noindex, nofollow")] + list(more)
        if n is not None: hs.append(("Content-Length", str(n)))
        if o and o == self.conf()["origin"]: hs += [("Access-Control-Allow-Origin", o), ("Vary", "Origin"), ("Access-Control-Expose-Headers", "X-Chat")]
        if kind == "text/html": hs.append(("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'"))
        for k, v in hs: self.send_header(k, v)
        self.end_headers()
    def send(self, body, kind="application/json", code=200, more=()):
        b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode(); self.heads(kind, len(b), code, more); self.wfile.write(b)
    def go(self, url, more=()):
        self.send_response(302)
        for k, v in [("Location", url), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"), ("Content-Length", "0")] + list(more): self.send_header(k, v)
        self.end_headers()
    def do_OPTIONS(self):
        o = self.headers.get("Origin")
        if not self.mine() or not o or o != self.conf()["origin"]: return self.send({}, code=403)
        self.send_response(204)
        for k, v in (("Access-Control-Allow-Origin", o), ("Vary", "Origin"), ("Access-Control-Allow-Methods", "GET, POST"), ("Access-Control-Allow-Headers", "Content-Type"), ("Access-Control-Max-Age", "600"), ("Content-Length", "0")): self.send_header(k, v)
        self.end_headers()
    def do_GET(self):
        if not self.mine(): return self.send({}, code=403)
        c = self.conf(); path, _, q = self.path.partition("?")
        if path == "/": return self.send(door_page(OUTPAGE, c).replace("%WHERE%", DOORSET["where"][bool(cloud_conf())]), "text/html")
        if path == "/favicon.svg": return self.send(FAVICON, "image/svg+xml")
        if path == "/manifest.webmanifest": return self.send(door_manifest(c), "application/manifest+json")
        if path in ("/icon-192.png", "/icon-512.png"): return self.send(base64.b64decode(ICONS[path[6:9]]), "image/png")  # 앱으로 설치할 때 쓰는 그림
        if path == "/s":
            u = self.who(); me = {"name": u.get("name", ""), "email": u.get("email", ""), "ok": u.get("ok"), "admin": u["admin"]} if u else None
            if u and u["admin"]: me["pending"] = sum(1 for x in door_users() if x["ok"] is None and not x["admin"])
            return self.send({"svr": VERSION, "name": c["name"], "login": bool(c["google"]), "wait": DOOR["n"], "busy": running(), "theme": c["theme"], "adult": c["adult"], "user": me})
        if path == "/login":  # 구글 로그인 화면으로 보낸다. 돌아올 때 이 브라우저가 맞는지 보려고 state와 nonce를 쿠키에 잠깐 둔다
            if not c["google"]: return self.send({}, code=404)
            st, no = os.urandom(16).hex(), os.urandom(16).hex(); back = ("http://" if self.local() else "https://") + self.headers.get("Host") + "/"
            return self.go("https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({"client_id": c["google"], "redirect_uri": back, "response_type": "id_token", "scope": "openid email profile", "nonce": no, "state": st, "prompt": "select_account"}), [self.bake("svr_n", f"{st}.{no}", 600)])
        if path in ("/admin", "/admin/"):  # 관리자 페이지. 관리자 계정으로 로그인한 사람에게만 보인다
            u = self.who(); return self.send(door_page(ADMINPAGE, c), "text/html") if u and u["admin"] and path == "/admin/" else self.go("/admin/" if u and u["admin"] else "/")
        if path == "/admin/users":
            u = self.who(); return self.send(door_users()) if u and u["admin"] else self.send({}, code=403)
        if path == "/admin/devices":  # 기록을 클라우드로 보내는 PC들(중심 PC의 관리자만 보고 승인한다)
            u = self.who()
            if not (u and u["admin"]): return self.send({}, code=403)
            try: ds = cloud_devices() if cloud_conf() else None
            except OSError: ds = None
            return self.send({"on": bool(cloud_conf()), "devices": ds})
        if path == "/admin/rules":  # 모든 계정에 적용하는 기본 규칙(관리자만 본다)
            u = self.who(); return self.send({"rules": pref_get()}) if u and u["admin"] else self.send({}, code=403)
        if path in ("/chats", "/chat"):
            u = self.who()
            if not u or u.get("ok") is not True: return self.send({}, code=401)
            if path == "/chats": return self.send(chat_list(u["sub"]), more=[self.bake("svr_s", self.cookie("svr_s"), DOORSET["cookie"] * 86400)])  # 쓸 때마다 쿠키의 날을 다시 늘려, 로그아웃할 때까지 이어지게 한다
            return self.send(chat_get(u["sub"], q[3:] if q.startswith("id=") else ""))
        self.send({}, code=404)
    def do_POST(self):
        if not self.mine() or not self.friend() or (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json": return self.send({}, code=403)
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: n = -1
        if not 0 < n <= 40000: return self.send({}, code=413)
        try: d = json.loads(self.rfile.read(n))
        except (ValueError, OSError): return self.send({}, code=400)
        if not isinstance(d, dict): return self.send({}, code=400)
        c = self.conf()
        if self.path == "/auth":  # 구글에서 돌아온 화면이 신분 토큰을 건넨다. 진짜인지 보고 세션 표(쿠키)를 준다
            st, _, no = self.cookie("svr_n").partition("."); gone = self.bake("svr_n", "", 0); t = d.get("id_token")
            cl = google_claims(t, c["google"], no) if c["google"] and st and no and isinstance(t, str) and len(t) < 8000 and isinstance(d.get("state"), str) and hmac.compare_digest(d["state"].encode(), st.encode()) else None
            if not cl: return self.send({"ok": False, "msg": "구글 로그인을 확인하지 못했습니다. 다시 해 주세요."}, code=401, more=[gone])
            return self.send({"ok": True}, more=[gone, self.bake("svr_s", door_login(cl), DOORSET["cookie"] * 86400)])
        if self.path == "/out": door_logout(self.cookie("svr_s")); return self.send({"ok": True}, more=[self.bake("svr_s", "", 0)])
        if self.path not in ("/ask", "/del", "/admin/rules", "/admin/set", "/admin/dev", "/admin/theme", "/admin/adult"): return self.send({}, code=404)
        u = self.who()
        if not u: return self.send({"ok": False, "msg": "로그인해 주세요."}, code=401)
        if self.path == "/admin/set":  # 관리자만: 계정을 승인하거나 막는다. 관리자 자신은 바꾸지 않는다
            if not u["admin"]: return self.send({}, code=403)
            ok = isinstance(d.get("ok"), bool) and isinstance(d.get("id"), str) and re.fullmatch(r"[0-9]{5,40}", d["id"]) and d["id"] != u["sub"]
            return self.send({"ok": bool(ok and door_user(d["id"], d["ok"]))})
        if self.path == "/admin/theme":  # 관리자만: 화면 색(다크·라이트)을 고른다. 모든 사용자의 화면에 적용된다
            if not u["admin"]: return self.send({}, code=403)
            if d.get("mode") not in ("dark", "light"): return self.send({"ok": False}, code=400)
            door_switch(theme=d["mode"]); return self.send({"ok": True, "theme": d["mode"]})
        if self.path == "/admin/adult":  # 관리자만: 성인 소설을 허용하거나 막는다(기본은 허용. 성인 인증은 아직 없다). 34판부터 관리 화면에 이 칸이 없다(사용자가 나중에 다시 넣는다고 함. 뺀 부분은 svr-setup의 later 폴더)
            if not u["admin"]: return self.send({}, code=403)
            if not isinstance(d.get("on"), bool): return self.send({"ok": False}, code=400)
            door_switch(adult=d["on"]); return self.send({"ok": True, "adult": d["on"]})
        if self.path == "/admin/rules":  # 관리자만: 모든 계정에 적용할 기본 규칙을 적는다
            if not u["admin"]: return self.send({}, code=403)
            p = pref_set(d.get("rules")); return self.send({"ok": True, "rules": p}) if p is not None else self.send({"ok": False}, code=400)
        if self.path == "/admin/dev":  # 관리자만: 기록을 보내려는 PC를 승인하거나 막는다
            if not u["admin"]: return self.send({}, code=403)
            try: return self.send({"ok": bool(cloud_conf()) and cloud_approve(d.get("id"), d.get("ok"))})
            except OSError: return self.send({"ok": False})
        if u.get("ok") is not True: return self.send({"ok": False, "msg": "승인을 기다리는 중입니다."}, code=403)
        if self.path == "/del":
            f = chat_file(u["sub"], d.get("id"))
            try: f and f.unlink()
            except OSError: pass
            CLOUDNOW["kick"] = True; return self.send({"ok": True})  # 지운 대화는 클라우드에서도 곧 지운다
        q, cid = d.get("text"), d.get("chat")
        if not isinstance(q, str) or not q.strip() or len(q) > DOORSET["chars"]: return self.send({"ok": False, "msg": "물음이 없거나 너무 깁니다."}, code=400)
        q = q.strip(); old = chat_get(u["sub"], cid)
        if not old:  # 새 대화
            if len(chat_list(u["sub"])) >= DOORSET["chats"]: return self.send({"ok": False, "msg": "대화가 너무 많습니다. 지난 대화를 지운 뒤 다시 해 주세요."}, code=400)
            cid = os.urandom(6).hex()
        adult = bool(c["adult"]) and (chat_adult(u["sub"], cid) or bool(adult_ask(old + [{"role": "user", "content": q}])))  # 성인 소설을 부탁한 물음이면 소설가 머리말로 쓴다. 따로 켜는 단추는 없다(22판). 성인 소설을 쓴 대화에서는 그 뒤의 말을 모두 그 소설에 대한 주문으로 본다(24판: "그녀의 ... 묘사" 같은 말을 평소 물음으로 보고 위키백과를 찾던 것을 고침). 관리자가 꺼 두면 평소처럼 답한다
        novel = [] if adult else novel_ask(old + [{"role": "user", "content": q}])  # 일반 소설을 부탁한 줄기(40판)
        ms =[{"role": m["role"], "content": m["content"][-DOORSET["chars"]:] if novel else m["content"][:DOORSET["chars"]]} for m in old[-4:]] + [{"role": "user", "content": q}]
        self.heads("text/plain", more=[("X-Chat", cid)]); lk, done, got, turn, note, warm = threading.Lock(), threading.Event(), [], [], [], lambda: bool(ENG) and ENG.get("url") == URL
        def put(b):
            with lk: self.wfile.write(b); self.wfile.flush()
        def tick():  # 지금 무엇을 하는지(\x02와 글자 하나: q 차례를 기다림, b 두뇌를 켬, t 생각함) 바뀔 때마다 알리고, 연결이 끊기지 않게 20초마다 빈 글자를 보낸다. 화면은 이 글자들을 지운다
            said, t0 = b"", time.time()
            while not done.wait(min(.25, DOORSET["tick"])):
                s = b"\x02q" if not turn else b"\x02b" if turn[0] and not warm() else b"\x02t"
                try:
                    if s != said and not got: put(s); said = s
                    elif time.time() - t0 >= DOORSET["tick"]: put(b"\x01"); t0 = time.time()
                except OSError: return dead.set()
        dead = threading.Event()  # 기다리는 동안 화면이 닫히거나 중단을 누르면 선다: 그 물음은 두뇌에 넘기지 않는다
        with DOORLOCK: full = DOOR["n"] > DOORSET["wait"]; DOOR["n"] += not full
        try:
            if full: return put("지금 기다리는 물음이 많습니다. 조금 뒤에 다시 물어봐 주세요.".encode())
            threading.Thread(target=tick, daemon=True).start()
            try:
                with DOORTURN:  # 한 번에 하나씩 답한다. 나머지는 줄을 선다
                    if dead.is_set(): raise ConnectionAbortedError
                    turn.append(engine_on() and not warm())  # 두뇌가 꺼져 있었으면 켜지는 동안 그렇게 알린다
                    for x in talk(ms, out=True, who=u["sub"], chat=cid, adult=adult, novel=novel): got.append(x); put(x.encode())
            finally:  # 화면이 닫혀 연결이 끊겨도, 그때까지 받은 답은 대화에 남긴다
                a = "".join(got).rpartition("\x00")[2].strip()
                if a: chat_add(u["sub"], cid, q, a, adult, bool(novel), bool(novel) and novel_fresh(novel))
                if a and (adult or novel): note.append(a)
        except Halt as e: self.last(put, str(e))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError): pass
        except Exception as e: self.last(put, f"\n답을 받지 못했습니다: {type(e).__name__}")
        finally:
            done.set()
            if not full:
                with DOORLOCK: DOOR["n"] -= 1
            if note: threading.Thread(target=story_keep, args=(u["sub"], cid, q, note[0], adult), daemon=True).start()  # 소설 대화면 인물·배경·줄거리를 뒤에서 고쳐 적어 둔다(27판). 이 물음을 센 것을 뺀 뒤에 시작한다: 기다리는 물음이 있으면 적지 않는다
    def last(self, put, s):
        try: put(s.encode())
        except OSError: pass
def tunnel_cmd(c):
    """터널 프로그램(svr 폴더의 tunnel 안 cloudflared)을 켜는 명령. 프로그램이나 터널 이름이 없으면 None(그때는 문만 열어 둔다)."""
    exe = HOME / "tunnel" / ("cloudflared.exe" if os.name == "nt" else "cloudflared")
    return [str(exe), "tunnel", "--no-autoupdate", "run", "--url", f"http://127.0.0.1:{c['port']}", c["tunnel"]] if c["tunnel"] and exe.is_file() else None
def tunnel_stop():
    p = DOOR["p"]; DOOR["p"] = None
    try:
        if p and p.poll() is None: p.kill(); p.wait(15)
    except (OSError, subprocess.SubprocessError): pass
def tunnel_sweep():
    """지난번에 켜 두고 못 끈 터널 프로그램이 남아 있으면 끈다(번호가 같고 이름이 cloudflared인 것만)."""
    f = HOME / "tunnel.pid"; no = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try: pid = int(f.read_text(encoding="utf-8").strip())
    except (OSError, ValueError): return
    try:
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=30, creationflags=no)
            if "cloudflared" in (r.stdout or "").lower(): subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30, creationflags=no)
        elif "cloudflared" in Path(f"/proc/{pid}/cmdline").read_text(errors="replace"): os.kill(pid, 15)
    except (OSError, subprocess.SubprocessError): pass
    try: f.unlink()
    except OSError: pass
def door_step():
    """설정을 보고 바깥 문과 터널을 켜거나 끈다."""
    c, srv = door_conf(), DOOR["srv"]
    if srv and (not c or c["port"] != srv.server_address[1]): DOOR["srv"] = None; srv.shutdown(); srv.server_close(); srv = None
    if c and not srv: DOOR["srv"] = srv = Server(("127.0.0.1", c["port"]), Door); threading.Thread(target=srv.serve_forever, daemon=True).start()
    cmd = tunnel_cmd(c) if c and srv else None; p = DOOR["p"]
    if p and cmd != DOOR.get("cmd"): tunnel_stop(); p = None
    if cmd and (not p or p.poll() is not None) and time.time() - DOOR["t"] > 30:  # 죽어 있으면 30초에 한 번만 다시 켠다
        DOOR["t"] = time.time()
        with (HOME / "tunnel.log").open("wb") as lg: DOOR["p"] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=lg, stderr=subprocess.STDOUT, cwd=str(HOME), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        DOOR["cmd"] = cmd; (HOME / "tunnel.pid").write_text(str(DOOR["p"].pid), encoding="utf-8")
def doorman(every=5):
    tunnel_sweep(); atexit.register(tunnel_stop)
    while True:
        try: door_step(); DOOR["said"] = ""
        except Exception as e:
            m = f"[바깥 문] 열지 못했습니다: {type(e).__name__}"
            if m != DOOR["said"]: DOOR["said"] = m; say(m)
        time.sleep(every)
# ---------- 클라우드 기록: 연습 기록(켜 둔 PC 모두)과 바깥 문의 계정·대화(중심 PC)를 Cloudflare 디비(D1)에 쌓는다 ----------
# 받는 문(Worker)은 PC마다 스스로 만든 열쇠와 관리자의 승인을 본다. 열쇠는 이 PC의 cloud.json에만 있고 화면·기록·공유 파일로 나가지 않는다. 기본은 꺼져 있다(설정의 cloud가 true일 때만 보낸다).
CLOUD, CLOUDIN, CLOUDLOCK, CLOUDRUN, CLOUDNOW = HOME / "cloud.json", HOME / "train" / "cloud", threading.RLock(), threading.Lock(), {"kick": True, "t": "", "err": ""}
CLOUDSET = {"url": "https://svr-in.recordishapp.com", "every": 600, "rows": 100, "bytes": 300_000, "row": 200_000, "chat": 1_000_000}
def cloud_conf():
    """클라우드 기록 설정. 꺼져 있으면 None. 받는 문 주소는 정해져 있고, 설정의 cloud_url로 바꿀 수 있다."""
    c = load(CONF, {}); u = c.get("cloud_url")
    return {"url": u if isinstance(u, str) and re.fullmatch(r"https://[a-z0-9.-]{4,80}|http://127\.0\.0\.1:\d{2,5}", u) else CLOUDSET["url"]} if c.get("cloud") is True else None
def cloud_me(**k):
    """이 PC의 번호·열쇠와 어디까지 보냈는지. 번호와 열쇠는 처음에 스스로 만든다. k를 주면 그 값을 적어 둔다."""
    with CLOUDLOCK:
        m = load(CLOUD, None)
        if m is None and CLOUD.exists(): raise OSError("cloud.json")  # 잠깐 못 읽었다고 열쇠를 새로 만들면 승인이 날아간다
        if not (isinstance(m, dict) and re.fullmatch(r"[0-9a-f]{16}", str(m.get("id"))) and re.fullmatch(r"[A-Za-z0-9_-]{43}", str(m.get("key")))): m, k = {}, {"id": os.urandom(8).hex(), "key": base64.urlsafe_b64encode(os.urandom(32)).rstrip(b"=").decode(), **k}
        if k: m.update(k); store(CLOUD, m)
        return m
def cloud_call(path, **body):
    """받는 문에 묻는다. 답에 HTTP 번호를 code로 붙여 돌려준다. 꺼져 있거나 닿지 않으면 OSError."""
    c = cloud_conf()
    if not c: raise OSError("off")
    m = cloud_me(); q = urllib.request.Request(c["url"] + path, json.dumps({"id": m["id"], "key": m["key"], **body}, ensure_ascii=False).encode(), {"Content-Type": "application/json", "User-Agent": f"svr/{VERSION}"})
    try:
        with urllib.request.urlopen(q, timeout=30) as r: d, code = json.loads(r.read(30_000_000)), r.status
    except urllib.error.HTTPError as e:
        code = e.code
        try: d = json.loads(e.read(100_000))
        except ValueError: d = {}
    except ValueError: raise OSError("answer")
    return {**(d if isinstance(d, dict) else {}), "code": code}
def cloud_need(r, what):
    if r.get("ok") is not True: raise OSError(f"{what} {r.get('code')}")
def cloud_step():
    """한 번: 인사(등록과 승인 확인) → 연습 기록 보내기 → 중심 PC면 계정·대화를 보내고 다른 PC의 기록을 받는다."""
    if not cloud_conf(): return
    r = cloud_call("/hello", ver=VERSION, tag=device())
    if r["code"] not in (200, 403): raise OSError(f"hello {r['code']}")
    m = cloud_me(ok=r.get("ok") if r["code"] == 200 and r.get("ok") in (None, True) else False, boss=r.get("boss") is True)
    if m["ok"] is not True: return
    lines = patient(lambda: DATA.read_text(encoding="utf-8", errors="replace")).splitlines() if DATA.exists() else []
    n = m["sent"] if type(m.get("sent")) is int and 0 <= m["sent"] <= len(lines) else 0  # 파일이 줄었으면(새로 깔았으면) 처음부터 다시 본다. 같은 줄은 디비가 한 번만 받는다
    while n < len(lines):
        rows, size = [], 0
        while n < len(lines) and len(rows) < CLOUDSET["rows"] and size < CLOUDSET["bytes"]:
            x = lines[n].strip(); n += 1
            if not x or len(x) > CLOUDSET["row"] or PRIVATE.search(x): continue  # 개인 정보로 보이는 글이 든 줄은 보내지 않는다
            try: ok = isinstance(json.loads(x), dict)
            except ValueError: ok = False
            if ok: rows.append(x); size += len(x.encode())
        if rows: cloud_need(cloud_call("/put", kind="attempts", rows=rows), "put")
        cloud_me(sent=n)
    if m["boss"]: cloud_door(); cloud_pull()
def cloud_door():
    """중심 PC만: 바깥 문의 계정과 대화를 올린다. 바뀐 것만 올리고, 지운 대화는 디비에서도 지운다."""
    m = cloud_me(); t = DOORUSERS.stat().st_mtime if DOORUSERS.exists() else 0
    if t and t != m.get("users"):
        us = load(DOORUSERS, {}); rows = [{"sub": s, "email": str(u.get("email") or "")[:200], "name": str(u.get("name") or "")[:200], "ok": u.get("ok") if isinstance(u.get("ok"), bool) else None, "t": str(u.get("t") or "")[:30]} for s, u in (us.items() if isinstance(us, dict) else []) if isinstance(u, dict) and re.fullmatch(r"[0-9]{5,40}", s)]
        for i in range(0, len(rows), CLOUDSET["rows"]): cloud_need(cloud_call("/put", kind="users", rows=rows[i:i + CLOUDSET["rows"]]), "users")
        cloud_me(users=t)
    old = m.get("chats") if isinstance(m.get("chats"), dict) else {}; new = dict(old)
    now = {f"{f.parent.name}/{f.stem}": f.stat().st_mtime for f in (DOORCHATS.glob("*/*.json") if DOORCHATS.is_dir() else []) if chat_file(f.parent.name, f.stem) and not chat_adult(f.parent.name, f.stem)}  # 성인용 대화는 올리지 않는다(올린 뒤에 성인용이 된 대화는 디비에서 지운다)
    try:
        for k, t in now.items():
            if old.get(k) == t: continue
            sub, cid = k.split("/"); c = load(chat_file(sub, cid), {}); c = c if isinstance(c, dict) else {}; ms = chat_get(sub, cid)
            while len(json.dumps(ms, ensure_ascii=False).encode()) > CLOUDSET["chat"]: ms = ms[2:]  # 아주 긴 대화는 뒤쪽만 올린다
            if ms: cloud_need(cloud_call("/put", kind="chats", rows=[{"sub": sub, "id": cid, "title": str(c.get("title") or "")[:200], "t": float(c["t"]) if type(c.get("t")) in (int, float) else 0.0, "ms": ms}]), "chats")
            new[k] = t
        gone = [k for k in old if k not in now]
        for i in range(0, len(gone), CLOUDSET["rows"]):
            cloud_need(cloud_call("/put", kind="chats", rows=[], gone=[dict(zip(("sub", "id"), k.split("/"))) for k in gone[i:i + CLOUDSET["rows"]]]), "gone")
            for k in gone[i:i + CLOUDSET["rows"]]: new.pop(k, None)
    finally:
        if new != old: cloud_me(chats=new)
def cloud_pull():
    """중심 PC만: 다른 PC들이 올린 연습 기록을 받아 둔다. 다음 연습을 시작할 때 여기서 다시 채점해(absorb) 통과한 것만 받는다."""
    m = cloud_me(); after = m["after"] if type(m.get("after")) is int and m["after"] >= 0 else 0; got = 0
    for _ in range(50):
        r = cloud_call("/pull", after=after); cloud_need(r, "pull")
        rows = [x for x in (r["rows"] if isinstance(r.get("rows"), list) else []) if isinstance(x, dict) and type(x.get("r")) is int and re.fullmatch(r"[0-9a-f]{16}", str(x.get("dev"))) and isinstance(x.get("data"), str)]
        if not rows: break
        CLOUDIN.mkdir(parents=True, exist_ok=True)
        with IO:
            for x in rows:
                with (CLOUDIN / f"{x['dev']}.jsonl").open("a", encoding="utf-8") as f: f.write(" ".join(x["data"].splitlines()) + "\n")
        after = max(x["r"] for x in rows); got += len(rows); cloud_me(after=after)
    return got
def cloud_info():
    """이 PC의 클라우드 기록 상태(열쇠는 내주지 않는다)."""
    m = load(CLOUD, {}); m = m if isinstance(m, dict) else {}
    return {"on": bool(cloud_conf()), "id": str(m.get("id") or ""), "ok": m.get("ok") if isinstance(m.get("ok"), bool) else None, "boss": m.get("boss") is True, "sent": m.get("sent") if type(m.get("sent")) is int else 0, "t": CLOUDNOW["t"], "err": CLOUDNOW["err"]}
def cloud_say(i):
    if not i["on"]: return "클라우드 기록: 꺼짐 (켜려면: python svr.py cloud on)"
    return f"클라우드 기록: 켜짐 / 이 PC 번호 {i['id'] or '(곧 만들어짐)'} / " + ("관리자의 승인을 기다리는 중" if i["ok"] is None else "막힘" if i["ok"] is False else f"승인됨{'(중심 PC)' if i['boss'] else ''}, 연습 기록 {i['sent']}줄까지 보냄") + (f" / 마지막 {i['t']}" if i["t"] else "") + (f" / 지금은 닿지 않음({i['err']})" if i["err"] else "")
def cloud_switch(on=None):
    """이 PC의 버튼 화면이나 명령으로만 켜고 끈다."""
    if on is not None: setconf(cloud=bool(on)); CLOUDNOW.update(kick=True, err="")
    return cloud_info()
def cloud_devices():
    """중심 PC만: 기록을 보내는 PC 목록(관리자 페이지에 보여 준다). 받지 못하면 None."""
    r = cloud_call("/devices"); me = cloud_me()["id"]
    return [{"id": str(x.get("id")), "ok": x.get("ok") if isinstance(x.get("ok"), bool) else None, "boss": x.get("boss") is True, "me": x.get("id") == me, "ver": x.get("ver") if type(x.get("ver")) is int else 0, "first": str(x.get("first") or ""), "last": str(x.get("last") or ""), "n": x.get("n") if type(x.get("n")) is int else 0} for x in r["devices"] if isinstance(x, dict)] if r.get("ok") is True and isinstance(r.get("devices"), list) else None
def cloud_approve(dev, ok):
    """중심 PC만: 기록을 보내려는 PC를 승인하거나 막는다."""
    return isinstance(dev, str) and bool(re.fullmatch(r"[0-9a-f]{16}", dev)) and isinstance(ok, bool) and cloud_call("/approve", dev=dev, ok=ok).get("ok") is True
def clouder(every=5):
    """켜져 있는 동안 10분마다(대화를 지우거나 설정을 바꾸면 곧바로) 클라우드에 보낸다. 인터넷이 없으면 다음에 다시 한다."""
    t0 = 0
    while True:
        time.sleep(every)
        if not (CLOUDNOW["kick"] or time.time() - t0 >= CLOUDSET["every"]) or not cloud_conf(): continue
        CLOUDNOW["kick"] = False; t0 = time.time()
        try:
            with CLOUDRUN: cloud_step()
            CLOUDNOW.update(t=time.strftime("%H:%M"), err="")
        except Exception as e: CLOUDNOW["err"] = f"{type(e).__name__}: {str(e)[:60]}"
def app_cmd(url):
    """버튼 화면을 주소창 없는 앱 창으로 여는 명령. 이 PC에 이미 있는 엣지나 크롬을 평소 프로필 그대로 쓴다(새로 받는 것도, 새 프로필도 없다). 기본 브라우저가 둘 중 하나면 그것을 먼저 쓴다. 쓸 수 없거나 설정 app을 false로 두었으면 None."""
    if os.name != "nt" or os.environ.get("BROWSER") or load(CONF, {}).get("app", True) is False: return None
    found = {}
    for k, rel in (("edge", r"Microsoft\Edge\Application\msedge.exe"), ("chrome", r"Google\Chrome\Application\chrome.exe")):
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            f = Path(os.environ.get(base) or "?") / rel
            if k not in found and f.is_file(): found[k] = f
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as key: first = "chrome" if "chrome" in str(winreg.QueryValueEx(key, "ProgId")[0]).lower() else "edge"
    except Exception: first = "edge"
    exe = found.get(first) or next(iter(found.values()), None); return [str(exe), f"--app={url}"] if exe else None
def open_ui(url):
    """버튼 화면을 연다. 앱 창으로 열 수 없으면 지금까지처럼 기본 브라우저로 연다."""
    c = app_cmd(url)
    try:
        if c: subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
    except OSError: pass
    webbrowser.open(url)
def no_window():
    """새 판을 넣는 프로그램이 svr 폴더에 nowin 파일을 두고 켜면 이번 한 번만 창을 열지 않는다. 10분 넘게 묵은 파일은 지우기만 한다."""
    f = HOME / "nowin"
    try: t = f.stat().st_mtime; f.unlink(); return time.time() - t < 600
    except OSError: return False
def is_up(url):
    """그 자리에 켜져 있는 것이 svr인가."""
    try:
        with urllib.request.urlopen(url, timeout=5) as r: return "SVR(스브르)" in r.read(4000).decode("utf-8", "replace")
    except (OSError, ValueError): return False
def web():
    load_tasks(); url = f"http://127.0.0.1:{PORT}"
    try: srv = Server(("127.0.0.1", PORT), Web)
    except OSError:
        if is_up(url): return None if no_window() else open_ui(url)  # 이미 켜져 있으면 화면만 연다
        raise Halt(f"이미 켜져 있는 것 같습니다. 브라우저에서 {url} 을 열어 보세요.")
    if patch():
        srv.server_close()
        if restart(): return
        srv = Server(("127.0.0.1", PORT), Web)
    take_packs(); threading.Thread(target=watcher, daemon=True).start(); threading.Thread(target=syncer, daemon=True).start(); threading.Thread(target=doorman, daemon=True).start(); threading.Thread(target=clouder, daemon=True).start()
    if load(CONF, {}).get("share"): threading.Thread(target=sync, daemon=True).start()
    print(f"버튼 화면: {url}\n이 창은 켜 두세요. 끝내려면 Ctrl+C")
    if shutil.which("termux-open-url"): subprocess.Popen(["termux-open-url", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not no_window(): threading.Timer(1, open_ui, [url]).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: STOP.set(); print("\n껐습니다.")

def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) > 1:
        if sys.argv[1] == "run": return run(float(sys.argv[2]) if len(sys.argv) > 2 else 20)
        if sys.argv[1] == "report": return report()
        if sys.argv[1] == "exam": load_tasks(); return score(sys.argv[2] if len(sys.argv) > 2 else brain(), "직접 시험")
        if sys.argv[1] == "web": return web()
        if sys.argv[1] == "share" and len(sys.argv) == 2 and (SHARE / ".git").exists(): load_tasks(); share_in(); share_out()
        if sys.argv[1] == "share": m = set_share(" ".join(sys.argv[2:])) if len(sys.argv) > 2 else sync(); return None if m.startswith("다른 PC") else print(m)
        if sys.argv[1] == "selftest": return selftest()
        if sys.argv[1] == "patch": return None if patch() else print("새 판이 없습니다.")
        if sys.argv[1] == "rollback": return print(rollback())
        if sys.argv[1] == "unshare": return print(set_share(""))
        if sys.argv[1] == "adopt": return print(adopt())
        if sys.argv[1] == "cloud": return print(cloud_say(cloud_switch({"on": True, "off": False}.get(sys.argv[2])) if len(sys.argv) > 2 else cloud_info()))
        if sys.argv[1] == "chats": return print(f"바깥 문에 쌓인 대화 {chat_learn()}개를 {DOORLEARN} 에 모았습니다.")
        if sys.argv[1] == "exam": load_tasks(); return score(sys.argv[2] if len(sys.argv) > 2 else brain(), "직접 시험")
        if sys.argv[1] == "web": return web()
        return print("쓰는 법: python svr.py [web | run 분 | report | exam 모델 | share 폴더 | unshare | patch | rollback | adopt]")
    while True:
        print("\n== 스브르 ==\n 1. 스스로 코딩하기(20분)\n 2. 할 일 추가\n 3. 만든 것 쓰기\n 4. 성적 보기\n 5. 이전 판으로 되돌리기\n 6. AI와 대화\n 7. 버튼 화면 열기\n 0. 끝")
        try: c = input("번호: ").strip()
        except (EOFError, KeyboardInterrupt): return
        if c == "0": return
        f = {"1": run, "2": add, "3": use, "4": report, "5": undo, "6": chat, "7": web}.get(c)
        try: f and f()
        except Halt as e: print(e)
if __name__ == "__main__":
    try: main()
    except Halt as e: sys.exit(str(e))
