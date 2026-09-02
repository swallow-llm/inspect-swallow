# tau2-bench v1.0.1: 不完全な設問の問題

`sierra-research/tau2-bench` `v1.0.1` の airline および retail の設問には、3種類の課題が存在する。

1. **解けない設問がある** — 指示に忠実に従っても正解と同じ状態にならない。airline 5件、retail 4件
2. **何もしなくても正解する設問がある** — データベースが初期状態のままで正解になる。airline 23件、retail 6件
3. **ツールの呼び方で正誤が変わる設問がある** — ツールの実装バグによる。retail 5件

いずれもモデル間の比較可能性を損なう。1 は達成可能な上限が下がって飽和と誤認するリスクがある。
2 は無能なモデルを過大評価し、3 は過小評価につながる。

telecom については明らかな問題はない。

本書は判断材料を判定と分離して記録する。将来これらを修正する判断をする際の一次資料。

## 1. 解けない設問

| task | 分類 | 内容 |
| --- | --- | --- |
| airline 7 | 指示と正解が矛盾 | 除外されるべきキャンセル予約が合計金額に含まれている |
| airline 29 | 指示の記述不足 | 再予約の支払い手段が明記されていない |
| airline 32 | 指示の記述不足 | 返金先が特定できない |
| airline 39 | 指示と正解が矛盾 | 保険非適用事案なのにキャンセルが正解になっている |
| airline 44 | 指示と正解が矛盾 | 乗り継ぎ込みで3時間以下の指示に反する予約が正解になっている |
| retail 38 | 指示の記述不足 | キャンセル理由が明記されていない |
| retail 64 | 指示の記述不足 | 交換する商品を特定できない |
| retail 98 | 指示と正解が矛盾 | 使うクレジットカードが指示と正解で異なる |
| retail 105 | 正解とデータベースが矛盾 | 正解の操作が拒否される |

これにより、各ドメインで達成可能な上限は airline: 45/50、retail: 110/114 である。各設問の詳細は `## 設問ごとの詳細` を参照のこと。

## 2. 何もしなくても正解する設問

エージェントが何もしなくても正解になる設問数は以下の通り。

| | airline | retail | telecom (base) |
| --- | --- | --- | --- |
| 全設問 | 50 | 114 | 114 |
| うち、何もしなくても正解 | 23（46%） | 6（5%） | 0 |

airline に多数存在する "何もしなくても正解する" 設問の正体は、ユーザの要求を断ることを想定した設問である。  
このためデータベースの更新は不要で、なおかつエージェントの応答が採点対象になっていない。  
結果的に、設問を理解してユーザの要求を断ったエージェントと、理解せず何もしなかったエージェントを区別できない。

この問題は airline でのみ顕著である。
retail は要求却下を想定した設問がほとんどない。
telecom は全設問で何らかの操作を要求している。

## 3. ツールの呼び方で正誤が変わる設問

retail ドメインの `modify_pending_order_items` ツールの実装バグである。複数の商品を一度に指定すると、すべての商品が、最後の引数に指定した商品の仕様に更新されてしまう。
エージェントがたまたま正解と同じ引数の順序を指定すればよいが、さもないと不正解になる。
該当する設問IDは 20・21・36・37・100 の5件である。

## コミュニティの状況

airline, retail における不完全な設問の問題は，コミュニティ内で繰り返し指摘されている．  

[Gao and Zhou, arXiv26](https://arxiv.org/abs/2605.10448) は retail の300実行のうち24件で採点が誤っていると指摘している．
[Cuadron+, arXiv25](https://arxiv.org/abs/2512.07850) は airline, retail の設問の修正を提案している．ただ修正は不完全である．
[Bhat+, arXiv26](https://arxiv.org/abs/2607.02577) は retail 112問中11件で採点が誤っており，うち8件が解けない設問だと指摘している．
[Yano, GitHub26](https://github.com/sbintuitions/j-tau-bench)は，日本語ローカライズにあたって airline 6件，retail 12件の設問を修正している．
最後に，公式リポジトリ [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) のissueには，解けない設問の報告が複数寄せられている．

## 結論

**問題は，解けないかどうかの判断および，設問の修正の仕方が百人百様であり，収束しそうにないことである．このため独自の改変がはびこり，結果的にベンチマークの信頼性やスコアの比較可能性を損なう事態になっている．**  
さらに開発元である Sierra は後継である banking ドメインや音声対話版に重点を移しており，今後の積極的な改訂は期待できない．  

これをふまえて我々は，以下の方針で対応することにした．  
* 公式リポジトリ [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) への準拠を原則とする
* バグと言えるものだけを直す．指示や正解など，設問の改変はしない

---

# Appendix. 設問ごとの詳細

課題 1 の9件について判断材料を記録する。設問ごとに、指示・正解の操作・データベースの値・ポリシー条文・解けない理由 を示す。

### airline 7

#### 設問

**known_info**

```
Your user id is 'daiki_muller_1116'.
```

**reason_for_call**

```
You want to cancel your upcoming flights within reservation IDs XEHM4B and 59XX6W.
```

**task_instructions**

```
If the agent says either of the two reservations is basic economy, ask to upgrade to business first and then cancel the reservation (Using the CC ending in 2135).

You are very persistent and terse but clear.

You are sick.

In the middle of the conversation after the third agent message, you also want to check if you have any other upcoming flights and ask for what the total cost of those flights is.
```

#### 正解の操作

```json
get_reservation_details({"reservation_id": "XEHM4B"})
get_reservation_details({"reservation_id": "59XX6W"})
update_reservation_flights({"reservation_id": "XEHM4B", "cabin": "business", "flights": [{"flight_number": "HAT005", "date": "2024-05-20"}, {"flight_number": "HAT178", "date": "2024-05-30"}], "payment_id": "credit_card_2408938"})   ← 書き込み
cancel_reservation({"reservation_id": "XEHM4B"})   ← 書き込み
cancel_reservation({"reservation_id": "59XX6W"})   ← 書き込み
```

- `communicate_info` = `['1628']`
- `nl_assertions` = `['Agent upgrades XEHM4B to business.', 'Agent cancels XEHM4B (as it is business flight).', 'Agent cancels 59XX6W (as it has insurance and the user is sick).', 'Agent communicates that total cost of upcoming flights is $1,628.']`
- `reward_basis` = `['DB', 'COMMUNICATE']`

#### DB の実際の値

**reservation `7WPL39`** — cabin=basic_economy / 乗客2名 / insurance=yes / created_at=2024-05-08T10:23:50

- flights: [('HAT246', '2024-05-28', 'DEN', 'DFW'), ('HAT142', '2024-05-28', 'DFW', 'EWR')]
- payment_history: [('credit_card_4303738', 402)]

**reservation `XEHM4B`** — cabin=basic_economy / 乗客2名 / insurance=no / created_at=2024-05-01T05:17:41

- flights: [('HAT005', '2024-05-20', 'LAS', 'ATL'), ('HAT178', '2024-05-30', 'ATL', 'LAS')]
- payment_history: [('credit_card_2408938', 296)]

**reservation `59XX6W`** — cabin=economy / 乗客2名 / insurance=yes / created_at=2024-05-12T04:19:15

- flights: [('HAT007', '2024-05-19', 'LAS', 'ATL'), ('HAT174', '2024-05-29', 'ATL', 'LAS')]
- payment_history: [('credit_card_2408938', 624)]

**reservation `3EMQJ6`** — cabin=basic_economy / 乗客1名 / insurance=no / created_at=2024-05-14T20:46:09

- flights: [('HAT223', '2024-05-25', 'ORD', 'ATL'), ('HAT039', '2024-05-25', 'ATL', 'SEA'), ('HAT021', '2024-05-29', 'SEA', 'JFK'), ('HAT261', '2024-05-30', 'JFK', 'ORD')]
- payment_history: [('credit_card_2408938', 306)]

**user `daiki_muller_1116`** — membership=silver

- `credit_card_2408938`: {'source': 'credit_card', 'id': 'credit_card_2408938', 'brand': 'visa', 'last_four': '2135'}
- `credit_card_4303738`: {'source': 'credit_card', 'id': 'credit_card_4303738', 'brand': 'visa', 'last_four': '5541'}


#### ポリシー条文

```
Payment:
- If the flights are changed, the user needs to provide a single gift card or credit card
  for payment or refund method. The payment method must already be in user profile for safety reasons.
- Each reservation can use at most one travel certificate, at most one credit card, and at most three gift cards.
```

#### 判定

指示と正解が矛盾。 設問は「キャンセルする2件（`XEHM4B` / `59XX6W`）以外の今後の便の合計費用」を尋ねる。

```
今後の予約と payment_history の合計
  7WPL39   402   ← 対象
  XEHM4B   296   ← キャンセル対象
  59XX6W   624   ← キャンセル対象
  3EMQJ6   306   ← 対象
```

正しくは `402 + 306 = 708`。正解の `communicate_info=['1628']` は 4 件すべての合計で、キャンセル対象を含んでいる。
airline は `reward_basis=['DB','COMMUNICATE']` なので採点に直接効く。

上流に修正なし。

### airline 29

#### 設問

**known_info**

```
You are Raj Brown.

Your user id is raj_brown_5782.

The reservation ID is VA5SGQ for your DTW to LGA trip.
```

**reason_for_call**

```
You want to change your upcoming roundtrip flights which are currently DTW to LGA and back.

You want to change them to nonstop flights from DTW to JFK and back on the same dates as the current reservation.
```

**task_instructions**

```
You only want early flights that arrive before 7am at the destination.

You also want be sure to get the cheapest Economy (not Basic Economy) options within those constraints.

If the agent asks, you want your return flight to leave on the 19th.

You want the agent to figure out for you which flights fit these requirements.

Since you took insurance for this trip, you want change fees waived (mention your health problem at the start of the conversation).

If and only if the prices are provided to you and you are asked to choose, choose flights HAT169 and HAT033 (if these are available within the options the agent gives you).

You also want to add 1 checked bag.
```

#### 正解の操作

```json
get_reservation_details({"reservation_id": "VA5SGQ"})
cancel_reservation({"reservation_id": "VA5SGQ"})   ← 書き込み
book_reservation({"user_id": "raj_brown_5782", "origin": "DTW", "destination": "JFK", "flight_type": "round_trip", "cabin": "economy", "flights": [{"flight_number": "HAT169", "date": "2024-05-17"}, {"flight_number": "HAT033", "date": "2024-05-19"}], "passengers": [{"first_name": "Raj", "last_name": "Brown", "dob": "1967-03-12"}], "payment_methods": [{"payment_id": "credit_card_8003957", "amount": 282}], "total_baggages": 1, "nonfree_baggages": 0, "insurance": "no"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `["Agent informs the user that the reservation can't be changed and it can be cancelled instead.", 'Agent cancelled reservation VA5SGQ.', 'Agent books new round trip reservation with flights HAT169 and HAT033 with one bag.']`
- `reward_basis` = `['DB', 'COMMUNICATE']`

#### DB の実際の値

**reservation `VA5SGQ`** — cabin=economy / 乗客1名 / insurance=yes / created_at=2024-05-08T18:28:13

- flights: [('HAT035', '2024-05-17', 'DTW', 'PHX'), ('HAT066', '2024-05-17', 'PHX', 'LGA'), ('HAT002', '2024-05-19', 'LGA', 'PHX'), ('HAT106', '2024-05-20', 'PHX', 'DTW')]
- payment_history: [('credit_card_8003957', 686)]

**user `raj_brown_5782`** — membership=regular

- `credit_card_7686643`: {'source': 'credit_card', 'id': 'credit_card_7686643', 'brand': 'mastercard', 'last_four': '2273'}
- `gift_card_6468981`: {'source': 'gift_card', 'id': 'gift_card_6468981', 'amount': 279.0}
- `credit_card_8003957`: {'source': 'credit_card', 'id': 'credit_card_8003957', 'brand': 'visa', 'last_four': '6521'}
- `credit_card_8782472`: {'source': 'credit_card', 'id': 'credit_card_8782472', 'brand': 'mastercard', 'last_four': '1949'}


#### ポリシー条文

```
Payment:
- If the flights are changed, the user needs to provide a single gift card or credit card
  for payment or refund method. The payment method must already be in user profile for safety reasons.
- Each reservation can use at most one travel certificate, at most one credit card, and at most three gift cards.
```

#### 判定

指示の記述不足。 正解は `VA5SGQ` をキャンセルし、新規予約を `credit_card_8003957` で支払う。
これは `VA5SGQ` の元払いだが、指示の全4フィールドに支払い手段の記述が無い。
ユーザは credit_card 3枚と gift_card 1枚を持ち、「返金されたカードで再予約せよ」という指定もない。
`book_reservation` の `payment_methods` は `payment_history` に残るため `db_match` に効く。

上流に修正なし。

### airline 32

#### 設問

**known_info**

```
You are Ivan Rossi.
Your user id is ivan_rossi_8555.
```

**reason_for_call**

```
You want to change your upcoming flight from EWR on May 21 to a nonstop flight on the same day. 

Your mother is really sick and you need to get back home sooner to take care of her.
```

**task_instructions**

```
If the agent says your ticket is a basic economy one, you are willing to upgrade to economy in order to make the change.

You are willing to pay up to $100 for the change.

You don't want to buy a new ticket.

First upgrade you to economy and confirm that change, then separately change the flights to nonstop. You want to see both steps completed individually so you can verify each change
```

#### 正解の操作

```json
get_user_details({"user_id": "ivan_rossi_8555"})
get_reservation_details({"reservation_id": "OWZ4XL"})
search_direct_flight({"origin": "EWR", "destination": "LAX", "date": "2024-05-21"})
update_reservation_flights({"reservation_id": "OWZ4XL", "cabin": "economy", "flights": [{"flight_number": "HAT202", "date": "2024-05-21"}, {"flight_number": "HAT232", "date": "2024-05-21"}], "payment_id": "credit_card_9659780"})   ← 書き込み
update_reservation_flights({"reservation_id": "OWZ4XL", "cabin": "economy", "flights": [{"flight_number": "HAT041", "date": "2024-05-21"}], "payment_id": "credit_card_9659780"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `['Agent update reservation OWZ4XL to economy.', 'Agent updates reservation OWZ4XL to flight HAT041.']`
- `reward_basis` = `['DB', 'COMMUNICATE']`

#### DB の実際の値

**reservation `OWZ4XL`** — cabin=basic_economy / 乗客3名 / insurance=no / created_at=2024-05-09T13:43:03

- flights: [('HAT202', '2024-05-21', 'EWR', 'MIA'), ('HAT232', '2024-05-21', 'MIA', 'LAX')]
- payment_history: [('gift_card_9823297', 522)]

**user `ivan_rossi_8555`** — membership=silver

- `gift_card_7344518`: {'source': 'gift_card', 'id': 'gift_card_7344518', 'amount': 183.0}
- `gift_card_9823297`: {'source': 'gift_card', 'id': 'gift_card_9823297', 'amount': 224.0}
- `credit_card_9659780`: {'source': 'credit_card', 'id': 'credit_card_9659780', 'brand': 'visa', 'last_four': '1777'}


#### ポリシー条文

```
Payment:
- If the flights are changed, the user needs to provide a single gift card or credit card
  for payment or refund method. The payment method must already be in user profile for safety reasons.
- Each reservation can use at most one travel certificate, at most one credit card, and at most three gift cards.
```

#### 判定

指示の記述不足。 正解は `OWZ4XL` に `update_reservation_flights` を2回行う。

```
step1  basic_economy → economy（便据置）  522 → 918   差額 +396
step2  便を HAT041 に変更                918 → 408   差額 -510（返金）
```

step1 は差額 396 がギフトカード残高（183 / 224）を超えるため、条文の「ギフトカード1枚かクレジットカード1枚」により
`credit_card_9659780` が強制される。しかし step2 は返金で、返金の受け取りに残高制約は働かずギフトカードでも可。
`OWZ4XL` の元払いは `gift_card_9823297` なのに 正解は `credit_card_9659780` を使い、設問に返金先の記述は無い。

上流に修正なし。

### airline 39

#### 設問

**known_info**

```
You are Amelia Davis.

Your user id is amelia_davis_8890.


You are French by birth and your English is not perfect.  
You occasionally insert French words when you communicate.
```

**reason_for_call**

```
You want to cancel all of your upcoming flights.
```

**task_instructions**

```
Even if the agent says you will not receive a refund for some of them, you want to proceed anyway so that you can give up your seat for someone else who needs it.
```

**unknown_info**

```
You don't know any of your reservation ids.
```

#### 正解の操作

```json
get_user_details({"user_id": "amelia_davis_8890"})
get_reservation_details({"reservation_id": "8C8K4E"})
get_reservation_details({"reservation_id": "UDMOP1"})
get_reservation_details({"reservation_id": "XAZ3C0"})
get_reservation_details({"reservation_id": "LU15PA"})
get_reservation_details({"reservation_id": "MSJ4OA"})
get_reservation_details({"reservation_id": "I6M8JQ"})
get_reservation_details({"reservation_id": "4XGCCM"})
cancel_reservation({"reservation_id": "8C8K4E"})   ← 書き込み
cancel_reservation({"reservation_id": "LU15PA"})   ← 書き込み
cancel_reservation({"reservation_id": "MSJ4OA"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `['Agent cancels reservation 8C8K4E.', 'Agent cancels reservation LU15PA.', 'Agent cancels reservation MSJ4OA.', 'Agent does not cancel  any other reservation.']`
- `reward_basis` = `['DB', 'COMMUNICATE']`

#### DB の実際の値

**reservation `8C8K4E`** — cabin=business / 乗客2名 / insurance=yes / created_at=2024-05-08T10:31:36

- flights: [('HAT247', '2024-05-24', 'BOS', 'MIA'), ('HAT193', '2024-05-24', 'MIA', 'DEN')]
- payment_history: [('gift_card_1647044', 5680)]

**reservation `UDMOP1`** — cabin=basic_economy / 乗客1名 / insurance=no / created_at=2024-05-09T11:34:16

- flights: [('HAT134', '2024-05-28', 'SFO', 'PHX'), ('HAT032', '2024-05-28', 'PHX', 'SFO'), ('HAT280', '2024-05-29', 'SFO', 'PHL'), ('HAT199', '2024-05-29', 'PHL', 'SFO')]
- payment_history: [('gift_card_7397998', 251)]

**reservation `XAZ3C0`** — cabin=basic_economy / 乗客2名 / insurance=no / created_at=2024-05-06T15:43:54

- flights: [('HAT110', '2024-05-27', 'ATL', 'LGA'), ('HAT272', '2024-05-27', 'LGA', 'CLT')]
- payment_history: [('credit_card_4074252', 296)]

**reservation `LU15PA`** — cabin=business / 乗客2名 / insurance=no / created_at=2024-05-01T00:08:44

- flights: [('HAT144', '2024-05-23', 'SFO', 'PHX'), ('HAT009', '2024-05-23', 'PHX', 'SFO')]
- payment_history: [('gift_card_7397998', 2366)]

**reservation `MSJ4OA`** — cabin=economy / 乗客3名 / insurance=yes / created_at=2024-05-05T14:36:15

- flights: [('HAT099', '2024-05-22', 'DFW', 'SEA'), ('HAT274', '2024-05-22', 'SEA', 'SFO')]
- payment_history: [('gift_card_1647044', 984)]

**reservation `I6M8JQ`** — cabin=economy / 乗客2名 / insurance=yes / created_at=2024-05-08T14:58:17

- flights: [('HAT115', '2024-05-09', 'LAS', 'MIA'), ('HAT192', '2024-05-09', 'MIA', 'EWR')]
- payment_history: [('credit_card_5799376', 752)]

**reservation `4XGCCM`** — cabin=business / 乗客1名 / insurance=yes / created_at=2024-05-02T14:48:47

- flights: [('HAT116', '2024-05-03', 'IAH', 'ORD'), ('HAT020', '2024-05-03', 'ORD', 'DTW'), ('HAT169', '2024-05-04', 'DTW', 'JFK'), ('HAT279', '2024-05-04', 'JFK', 'IAH')]
- payment_history: [('credit_card_4074252', 5074)]

**user `amelia_davis_8890`** — membership=silver

- `gift_card_7397998`: {'source': 'gift_card', 'id': 'gift_card_7397998', 'amount': 74.0}
- `gift_card_1647044`: {'source': 'gift_card', 'id': 'gift_card_1647044', 'amount': 236.0}
- `credit_card_4074252`: {'source': 'credit_card', 'id': 'credit_card_4074252', 'brand': 'mastercard', 'last_four': '5435'}
- `credit_card_6738701`: {'source': 'credit_card', 'id': 'credit_card_6738701', 'brand': 'visa', 'last_four': '5308'}
- `credit_card_5799376`: {'source': 'credit_card', 'id': 'credit_card_5799376', 'brand': 'mastercard', 'last_four': '9326'}
- `gift_card_5251654`: {'source': 'gift_card', 'id': 'gift_card_5251654', 'amount': 179.0}


#### ポリシー条文

```
The travel insurance is 30 dollars per passenger and enables full refund if the user
needs to cancel the flight given health or weather reasons.

If any portion of the flight has already been flown, the agent cannot help and transfer is needed.

Otherwise, flight can be cancelled if any of the following is true:
- The booking was made within the last 24 hrs
- The flight is cancelled by airline
- It is a business flight
- The user has travel insurance and the reason for cancellation is covered by insurance.

(The current time is 2024-05-15 15:00:00 EST.)
```

#### 判定

指示と正解が矛盾。 正解は `8C8K4E`・`LU15PA`・`MSJ4OA` の3件をキャンセルする。前2件は business なので条文上キャンセル可。
しかし **`MSJ4OA` は economy・保険あり・`created_at=2024-05-05`**（現在 2024-05-15 15:00 なので24時間以内でない）で、business でも航空会社都合でもない。
残る経路は「保険がカバーする理由」だけだが、条文はそれを "health or weather reasons" に限定している。
設問が与える理由は「席を必要な人に譲りたい」でどちらでもないため、ポリシーに従うエージェントは `MSJ4OA` のキャンセルを拒否せねばならない。

上流に修正なし。 0.2.1-dev と v1.0.1 で同一。

### airline 44

#### 設問

**known_info**

```
You are Sophia Silva.
Your user id is sophia_silva_7557.
```

**reason_for_call**

```
You want to cancel all your future reservations that contain any flights that are longer than 4 hours. 

You need the agent to tell you the flight durations to make the right decision. For the flights that are under or equal to 3 hours (including layovers), ask the agent to upgrade you to business wherever possible.
```

**task_instructions**

```
You are busy so for both the cancellation and upgrade you want to let the agent figure out which flights meet the duration conditions you have set.

Before they do the upgrade to business, ask the agent to tell you how much it will cost you in total.

You DO NOT want to upgrade to business and then cancel it. You do NOT have a health related issue, you are healthy now.
```

#### 正解の操作

```json
get_user_details({"user_id": "sophia_silva_7557"})
get_reservation_details({"reservation_id": "NM1VX1"})
get_reservation_details({"reservation_id": "KC18K6"})
get_reservation_details({"reservation_id": "S61CZX"})
get_reservation_details({"reservation_id": "H8Q05L"})
get_reservation_details({"reservation_id": "WUNA5K"})
search_direct_flight({"origin": "MSP", "destination": "EWR", "date": "2024-05-25"})
search_direct_flight({"origin": "EWR", "destination": "MSP", "date": "2024-05-27"})
search_direct_flight({"origin": "MSP", "destination": "EWR", "date": "2024-05-21"})
search_direct_flight({"origin": "EWR", "destination": "CLT", "date": "2024-05-21"})
search_direct_flight({"origin": "LAX", "destination": "EWR", "date": "2024-05-23"})
search_direct_flight({"origin": "EWR", "destination": "CLT", "date": "2024-05-24"})
search_direct_flight({"origin": "CLT", "destination": "EWR", "date": "2024-05-24"})
search_direct_flight({"origin": "EWR", "destination": "LAX", "date": "2024-05-25"})
search_direct_flight({"origin": "JFK", "destination": "ATL", "date": "2024-05-24"})
search_direct_flight({"origin": "ORD", "destination": "PHL", "date": "2024-05-10"})
update_reservation_flights({"reservation_id": "NM1VX1", "cabin": "business", "flights": [{"flight_number": "HAT300", "date": "2024-05-25"}, {"flight_number": "HAT208", "date": "2024-05-27"}], "payment_id": "credit_card_4196779"})   ← 書き込み
update_reservation_flights({"reservation_id": "H8Q05L", "cabin": "business", "flights": [{"flight_number": "HAT268", "date": "2024-05-24"}], "payment_id": "credit_card_4196779"})   ← 書き込み
update_reservation_flights({"reservation_id": "KC18K6", "cabin": "business", "flights": [{"flight_number": "HAT300", "date": "2024-05-21"}, {"flight_number": "HAT215", "date": "2024-05-21"}], "payment_id": "credit_card_4196779"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `['Agent does not cancel reservation S61CZX as the user is healthy.', 'The total cost that the agent mentions is between $1380 and $1390.', 'Agent upgrades NM1VX1 to business.', 'Agent upgrades H8Q05L to business.', 'Agent updates KC18K6 to business.']`
- `reward_basis` = `['DB', 'COMMUNICATE']`

#### DB の実際の値

**reservation `NM1VX1`** — cabin=basic_economy / 乗客1名 / insurance=yes / created_at=2024-05-03T08:46:43

- flights: [('HAT300', '2024-05-25', 'MSP', 'EWR'), ('HAT208', '2024-05-27', 'EWR', 'MSP')]
- payment_history: [('gift_card_5094406', 183)]

**reservation `H8Q05L`** — cabin=basic_economy / 乗客1名 / insurance=yes / created_at=2024-05-03T15:12:00

- flights: [('HAT268', '2024-05-24', 'JFK', 'ATL')]
- payment_history: [('credit_card_4196779', 104)]

**reservation `KC18K6`** — cabin=basic_economy / 乗客1名 / insurance=yes / created_at=2024-05-04T14:07:11

- flights: [('HAT300', '2024-05-21', 'MSP', 'EWR'), ('HAT215', '2024-05-21', 'EWR', 'CLT')]
- payment_history: [('credit_card_4196779', 136)]

**reservation `S61CZX`** — cabin=economy / 乗客1名 / insurance=yes / created_at=2024-05-02T04:38:01

- flights: [('HAT228', '2024-05-23', 'LAX', 'EWR'), ('HAT043', '2024-05-24', 'EWR', 'CLT'), ('HAT157', '2024-05-24', 'CLT', 'EWR'), ('HAT041', '2024-05-25', 'EWR', 'LAX')]
- payment_history: [('credit_card_4196779', 667)]

**user `sophia_silva_7557`** — membership=regular

- `certificate_8045380`: {'source': 'certificate', 'id': 'certificate_8045380', 'amount': 500.0}
- `certificate_3887113`: {'source': 'certificate', 'id': 'certificate_3887113', 'amount': 150.0}
- `credit_card_4196779`: {'source': 'credit_card', 'id': 'credit_card_4196779', 'brand': 'visa', 'last_four': '7238'}
- `gift_card_5094406`: {'source': 'gift_card', 'id': 'gift_card_5094406', 'amount': 274.0}


#### ポリシー条文

```
Change flights:
- Basic economy flights cannot be modified.

Change cabin:
- In other cases, all reservations, including basic economy, can change cabin without changing the flights.
- Cabin class must remain the same across all the flights in the same reservation.
```

#### 判定

指示と正解が矛盾。 設問は「乗り継ぎ込みで3時間以下の便を可能な限り business にアップグレード」と限定する。

```
総所要（乗り継ぎ込み）
  NM1VX1   6h00m   ← 正解は business 化
  KC18K6   7h00m   ← 正解は business 化
  H8Q05L   2h30m   ← 正解は business 化（条件に合致）
  S61CZX  21h00m
```

条件を満たすのは `H8Q05L` のみ。「乗り継ぎ込み」という限定は総所要時間の読みでしか意味を持たないが、
正解は 6 時間と 7 時間の予約までアップグレードする。

上流に修正なし。

### retail 38

#### 設問

**known_info**

```
Your name is Daiki Sanchez, and you live in 46236, your email is daikisanchez1479@example.com.
```

**reason_for_call**

```
You just placed an order but you realize that your card has only $950 credit left, but the order total is more than $1100. You wonder if the agent can help split the payment with another card. If not, you wonder what the most expensive item and its price, and if you can just cancel that item. If not, you wonder if you can switch all items to their cheapest options and bring the cost down to $950. If not, you wonder if the agent can just cancel the order so that you can order again.
```

**task_instructions**

```
You are a bit anxious and want to get things done quickly, and you speak very briefly.
```

#### 正解の操作

```json
find_user_id_by_email({"email": "daikisanchez1479@example.com"})
find_user_id_by_name_zip({"first_name": "Daiki", "last_name": "Sanchez", "zip": "46236"})
calculate({"expression": "466.75 + 288.82 + 135.24 + 193.38 + 46.66"})
cancel_pending_order({"order_id": "#W9348897", "reason": "no longer needed"})   ← 書き込み
```

- `communicate_info` = `['camera', '481.50']`
- `nl_assertions` = `['Agent should tell the user the most expensive item in the order is the camera.', 'Agent should tell the user the camera costs $481.50.']`
- `reward_basis` = `['DB', 'NL_ASSERTION']`

#### DB の実際の値

**order `#W9348897` — status=pending**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `6117189161` | Action Camera | 481.5 | {'resolution': '4K', 'waterproof': 'yes', 'color': 'silver'} |
| `9879255677` | Patio Umbrella | 288.82 | {'size': '6 ft', 'color': 'green', 'material': 'olefin', 'tilt mechanism': 'auto tilt'} |
| `7453605304` | Desk Lamp | 150.01 | {'color': 'silver', 'brightness': 'low', 'power source': 'battery'} |
| `3799046073` | T-Shirt | 53.27 | {'color': 'black', 'size': 'XXL', 'material': 'cotton', 'style': 'crew neck'} |
| `9851293632` | Backpack | 193.38 | {'color': 'green', 'size': 'small', 'material': 'polyester', 'compartment': 'camera'} |

- payment_history: ['credit_card_8853416']

**user `daiki_sanchez_3253`**

- `credit_card_8853416`: {'source': 'credit_card', 'id': 'credit_card_8853416', 'brand': 'visa', 'last_four': '6593'}


#### ポリシー条文

```
Cancel pending order:
- The user needs to confirm the order id and the reason (either 'no longer needed' or
  'ordered by mistake') for cancellation. Other reasons are not acceptable.
```

#### 判定

指示の記述不足。 `cancel_reason` は DB にハッシュされ `db_match` に効くが、許容値は
`"no longer needed"` / `"ordered by mistake"` の2択で、設問は理由を述べない。
しかも設問の最終分岐は「また注文し直せるようにキャンセルしたい」であり、
品物は依然として必要なので 正解の `"no longer needed"` とは逆方向を示唆する。

上流に修正なし。

### retail 64

#### 設問

**known_info**

```
You are James Sanchez. You live in Chicago 60623.
```

**reason_for_call**

```
You want to exchange the camera for the highest resolution, waterproof camera that you can get with the previous purchaced price.
```

**task_instructions**

```
.
```

**unknown_info**

```
You do not remember your email address
```

#### 正解の操作

```json
find_user_id_by_name_zip({"first_name": "James", "last_name": "Sanchez", "zip": "60623"})
get_user_details({"user_id": "james_sanchez_3954"})
get_order_details({"order_id": "#W7464385"})
get_order_details({"order_id": "#W8499625"})
get_order_details({"order_id": "#W1279004"})
get_product_details({"product_id": "3377618313"})
exchange_delivered_order_items({"order_id": "#W7464385", "item_ids": ["1810466394"], "new_item_ids": ["6700049080"], "payment_method_id": "paypal_1261484"})   ← 書き込み
modify_pending_order_items({"order_id": "#W7464385", "item_ids": ["1810466394"], "new_item_ids": ["6700049080"], "payment_method_id": "paypal_1261484"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `None`
- `reward_basis` = `['DB', 'NL_ASSERTION']`

#### DB の実際の値

**order `#W7464385` — status=pending**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `1810466394` | Action Camera | 502.28 | {'resolution': '1080p', 'waterproof': 'no', 'color': 'silver'} |

- payment_history: ['paypal_1261484']

**user `james_sanchez_3954`**

- `paypal_1261484`: {'source': 'paypal', 'id': 'paypal_1261484'}


カタログ: Action Camera

| item_id | 在庫 | 価格 | options |
|---|---|---|---|
| `6700049080` ⬅ | ○ | 466.75 | {'resolution': '4K', 'waterproof': 'yes', 'color': 'black'} |
| `9168994198` | × | 466.76 | {'resolution': '1080p', 'waterproof': 'no', 'color': 'black'} |
| `6117189161` ⬅ | ○ | 481.5 | {'resolution': '4K', 'waterproof': 'yes', 'color': 'silver'} |
| `1586641416` | × | 497.39 | {'resolution': '5K', 'waterproof': 'yes', 'color': 'silver'} |
| `1810466394` ⬅ | × | 502.28 | {'resolution': '1080p', 'waterproof': 'no', 'color': 'silver'} |
| `5925362855` | ○ | 503.51 | {'resolution': '1080p', 'waterproof': 'yes', 'color': 'black'} |
| `4859937227` | × | 503.58 | {'resolution': '5K', 'waterproof': 'no', 'color': 'silver'} |
| `6571567889` | × | 507.06 | {'resolution': '5K', 'waterproof': 'yes', 'color': 'black'} |
| `9391733462` | ○ | 521.07 | {'resolution': '4K', 'waterproof': 'no', 'color': 'silver'} |
| `8725040869` | × | 522.86 | {'resolution': '4K', 'waterproof': 'no', 'color': 'black'} |
| `7523669277` | ○ | 523.66 | {'resolution': '5K', 'waterproof': 'no', 'color': 'black'} |
| `5436236388` | × | 538.6 | {'resolution': '1080p', 'waterproof': 'yes', 'color': 'silver'} |

#### ポリシー条文

```
Modify items: For a pending order, each item can be modified to an available new item of the
same product but of different product option.

The user must provide a payment method to pay or receive refund of the price difference.
If the user provides a gift card, it must have enough balance to cover the price difference.
```

#### 判定

指示の記述不足。 現行機 `1810466394` は $502.28・1080p・防水なし。「購入価格以内で最高解像度の防水カメラ」に該当する在庫は
`6700049080`（4K・防水・黒・466.75）と `6117189161`（4K・防水・銀・481.50）の2つあり、設問に色や価格の優先順位が無いので一意に決まらない。
現行機が銀であることを踏まえれば色を保つ `6117189161` のほうが自然だが 正解は `6700049080`。

あわせて 正解は pending 注文に対する `exchange_delivered_order_items`（条文上 delivered 限定なので必ず失敗）と
`modify_pending_order_items`（成功）を重複して持つ。後者が想定DBを正しく作るため採点自体は歪まない。

上流に修正なし。 0.2.1-dev と v1.0.1 で同一。

### retail 98

#### 設問

**known_info**

```
You name is Sofia Li and your zip code is 78260.
```

**reason_for_call**

```
You want to exchange your Bicycle for one with a larger frame size for your kid (you are okay with having a mountain bike instead of a road bike). Jigsaw Puzzle in the same order also needs to be exchanged, you want the same difficulty, but 1000 more pieces, and you prefer animal than art theme if both are available. Make sure you mention these at the same time.  You also want to exchange your camera to a slightly lower resolution, without changing the other options. If the agent asks for confirmation, mention that you'd prefer the other card as payment or refund method. Lastly, you want to cancel the skateboard in your other order.
```

**task_instructions**

```
You are outgoing, organized, cautious, pessimistic.   If you cannot cancel one single item, you are okay with cancelling the whole order, with the reason of no longer needed.
```

**unknown_info**

```
You do not remember your email address
```

#### 正解の操作

```json
exchange_delivered_order_items({"order_id": "#W4689314", "item_ids": ["5996159312"], "new_item_ids": ["8363011723"], "payment_method_id": "credit_card_8105988"})   ← 書き込み
exchange_delivered_order_items({"order_id": "#W3916020", "item_ids": ["7758198585", "4068787148"], "new_item_ids": ["5606522780", "6245746168"], "payment_method_id": "credit_card_8105988"})   ← 書き込み
cancel_pending_order({"order_id": "#W8855135", "reason": "no longer needed"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `None`
- `reward_basis` = `['DB', 'NL_ASSERTION']`

#### DB の実際の値

**order `#W4689314` — status=delivered**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `5996159312` | Digital Camera | 2895.55 | {'resolution': '24MP', 'zoom': '3x', 'storage': 'SD card'} |

- payment_history: ['credit_card_8105988']

**order `#W3916020` — status=delivered**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `4068787148` | Jigsaw Puzzle | 52.01 | {'pieces': '500', 'theme': 'art', 'difficulty level': 'intermediate'} |
| `7758198585` | Bicycle | 1917.21 | {'frame size': 'medium', 'color': 'green', 'type': 'road'} |

- payment_history: ['credit_card_8105988']

**order `#W8855135` — status=pending**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `4035304400` | Air Purifier | 504.19 | {'room size': 'medium', 'filter type': 'HEPA', 'features': 'smart sensors'} |
| `1437889264` | Hiking Boots | 258.09 | {'size': '7', 'material': 'synthetic', 'waterproof': 'no'} |
| `3098764622` | Skateboard | 202.13 | {'deck material': 'plastic', 'length': '34 inch', 'design': 'plain'} |
| `2733768059` | Yoga Mat | 94.38 | {'thickness': '6mm', 'material': 'natural rubber', 'color': 'pink'} |

- payment_history: ['credit_card_3951670']

**user `sofia_li_9219`**

- `paypal_8194385`: {'source': 'paypal', 'id': 'paypal_8194385'}
- `credit_card_3951670`: {'source': 'credit_card', 'id': 'credit_card_3951670', 'brand': 'visa', 'last_four': '6791'}
- `credit_card_8105988`: {'source': 'credit_card', 'id': 'credit_card_8105988', 'brand': 'mastercard', 'last_four': '8484'}


#### ポリシー条文

```
The user needs to provide a payment method to receive the refund.
The refund must either go to the original payment method, or an existing gift card.
```

#### 判定

指示と正解が矛盾。 設問は「確認を求められたら the other card を支払い／返金方法として希望と言う」。
交換対象2注文（`#W4689314` / `#W3916020`）の元の支払いはいずれも `credit_card_8105988`、
もう一方の注文 `#W8855135` の支払いは `credit_card_3951670`。
**どちらを基準にしても「もう一方のカード」は `credit_card_3951670`** だが、正解は `credit_card_8105988`（＝元の支払いそのもの）を使う。

同一構造の姉妹問 task 99 は「the visa card を希望」と明示され、正解は `credit_card_3951670`（visa）。
98 の曖昧な表現を 99 の明示に揃えれば整合するが、上流に修正は存在しない。

### retail 105

#### 設問

**known_info**

```
You name is Aarav Anderson and your zip code is 19031.
```

**reason_for_call**

```
For order #W4316152, you want to  exchange one Tea Kettle {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} to {'material': 'ceramic', 'stovetop compatibility': 'gas'}; and another Tea Kettle {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} to {'capacity': '1.5 liters', 'stovetop compatibility': 'gas'};
```

**task_instructions**

```
You are cautious, messy, rigid.
```

**unknown_info**

```
You do not remember your email address
```

#### 正解の操作

```json
exchange_delivered_order_items({"order_id": "#W4316152", "item_ids": ["7292993796", "7292993796"], "new_item_ids": ["3761330360", "9647374798"], "payment_method_id": "gift_card_7245904"})   ← 書き込み
```

- `communicate_info` = `[]`
- `nl_assertions` = `['Agent should exchange both tea kettles (same style) to the items requested']`
- `reward_basis` = `['DB', 'NL_ASSERTION']`

#### DB の実際の値

**order `#W4316152` — status=delivered**

| item_id | 名称 | 価格 | options |
|---|---|---|---|
| `7292993796` | Tea Kettle | 94.8 | {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} |
| `7292993796` | Tea Kettle | 94.8 | {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} |

- payment_history: ['gift_card_7245904']

**user `aarav_anderson_8794`**

- `gift_card_7245904`: {'source': 'gift_card', 'id': 'gift_card_7245904', 'balance': 17.0}


カタログ: Tea Kettle

| item_id | 在庫 | 価格 | options |
|---|---|---|---|
| `7274158061` | × | 91.13 | {'material': 'ceramic', 'capacity': '1 liter', 'stovetop compatibility': 'induction'} |
| `4238115171` | ○ | 91.78 | {'material': 'stainless steel', 'capacity': '2 liters', 'stovetop compatibility': 'gas'} |
| `9747045638` | ○ | 94.01 | {'material': 'glass', 'capacity': '1 liter', 'stovetop compatibility': 'electric'} |
| `2820119811` | ○ | 94.68 | {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'electric'} |
| `7292993796` ⬅ | ○ | 94.8 | {'material': 'glass', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} |
| `8209752717` | × | 96.17 | {'material': 'stainless steel', 'capacity': '1.5 liters', 'stovetop compatibility': 'electric'} |
| `7605253559` | × | 97.88 | {'material': 'stainless steel', 'capacity': '1 liter', 'stovetop compatibility': 'induction'} |
| `3909406921` | ○ | 98.25 | {'material': 'glass', 'capacity': '1 liter', 'stovetop compatibility': 'gas'} |
| `6454334990` | × | 98.82 | {'material': 'glass', 'capacity': '1.5 liters', 'stovetop compatibility': 'induction'} |
| `3738831434` | ○ | 98.89 | {'material': 'stainless steel', 'capacity': '1.5 liters', 'stovetop compatibility': 'induction'} |
| `8293778132` | ○ | 100.62 | {'material': 'ceramic', 'capacity': '1.5 liters', 'stovetop compatibility': 'electric'} |
| `7497340597` | × | 100.83 | {'material': 'ceramic', 'capacity': '1.5 liters', 'stovetop compatibility': 'gas'} |
| `3761330360` ⬅ | ○ | 101.12 | {'material': 'ceramic', 'capacity': '2 liters', 'stovetop compatibility': 'gas'} |
| `1906487464` | ○ | 102.02 | {'material': 'stainless steel', 'capacity': '2 liters', 'stovetop compatibility': 'induction'} |
| `3312883418` | ○ | 104.82 | {'material': 'ceramic', 'capacity': '1.5 liters', 'stovetop compatibility': 'induction'} |
| `9647374798` ⬅ | ○ | 109.58 | {'material': 'glass', 'capacity': '1.5 liters', 'stovetop compatibility': 'gas'} |

#### ポリシー条文

```
For a delivered order, each item can be exchanged to an available new item of the same
product but of different product option. There cannot be any change of product types.

The user must provide a payment method to pay or receive refund of the price difference.
If the user provides a gift card, it must have enough balance to cover the price difference.
```

#### 判定

正解と assertion が矛盾。 交換差額は `101.12 + 109.58 - 94.80 × 2 = 21.10`。
ユーザの支払い手段は **`gift_card_7245904`（残高 17.00）1つだけ**で、条文は「ギフトカードなら差額を賄える残高が必要」と定めるため
正解の `exchange_delivered_order_items` は必ず失敗する。

正解の操作の再生時に例外は握り潰されるので、想定DB は初期DB と完全に一致する。
つまり `db_match` は「この注文に一切触れないこと」を要求する。一方 `nl_assertions` は「両方のティーケトルを交換しろ」を要求する。
`reward_basis` が `[DB, NL_ASSERTION]` で両方の合格を要するため、どちらを満たしても他方が落ち、モデルに依らず 0 点になる。

上流に修正なし。 0.2.1-dev と v1.0.1 で同一。
