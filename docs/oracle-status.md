# Isaac Sim Oracle 验收

通过的参考轨迹均在 Isaac Sim 5.1 中从初始状态回放并完成物理判分。2026 年 12 月 15 日新增的轨迹通过 Harbor 打包生成的 `solve.sh` 回放，并由容器内的独立 verifier 给出奖励 1。
待验证 0 项，试跑未通过 34 项，通过 62 项，场景待确认 4 项。


| 任务 | 状态 | 步数或判分依据 |
| --- | --- | --- |
| `droid_001` | 试跑未通过 | 马克笔释放后未稳定落在锅底。 |
| `droid_002` | 试跑未通过 | 夹住糖果条后，放入第一层架子的目标位姿未能达到。 |
| `droid_003` | 通过 | 541 |
| `droid_004` | 试跑未通过 | inside: chips；task conditions need 15 consecutive final control steps |
| `droid_005` | 试跑未通过 | 从杯中提笔时未能保持夹持。 |
| `droid_006` | 通过 | 513 |
| `droid_007` | 通过 | 701 |
| `droid_008` | 通过 | 581 |
| `droid_009` | 通过 | 587 |
| `droid_010` | 通过 | 619 |
| `droid_011` | 通过 | 421 |
| `droid_012` | 试跑未通过 | inside: glass；task conditions need 15 consecutive final control steps |
| `droid_013` | 通过 | 509 |
| `droid_014` | 通过 | 521 |
| `droid_015` | 通过 | 689 |
| `droid_016` | 试跑未通过 | on: clear_container；task conditions need 15 consecutive final control steps |
| `droid_017` | 通过 | 575 |
| `droid_018` | 通过 | 386 |
| `droid_019` | 通过 | 361 |
| `droid_020` | 通过 | 601 |
| `droid_021` | 试跑未通过 | table: black_lid；task conditions need 15 consecutive final control steps |
| `droid_022` | 通过 | 599 |
| `droid_023` | 通过 | 869 |
| `droid_024` | 通过 | 332 |
| `droid_025` | 试跑未通过 | inside: tissues；task conditions need 15 consecutive final control steps |
| `droid_026` | 通过 | 551 |
| `droid_027` | 通过 | 431 |
| `droid_028` | 通过 | 583 |
| `droid_029` | 试跑未通过 | on: white_book；task conditions need 15 consecutive final control steps |
| `droid_030` | 通过 | 575 |
| `droid_031` | 通过 | 491 |
| `droid_032` | 通过 | 463 |
| `droid_033` | 通过 | 495 |
| `droid_034` | 通过 | 671 |
| `droid_035` | 通过 | 599 |
| `droid_036` | 试跑未通过 | on: gray_towel；task conditions need 15 consecutive final control steps |
| `droid_037` | 试跑未通过 | grasp: white_sheet；task conditions need 15 consecutive final control steps |
| `droid_038` | 试跑未通过 | grasp: white_tissue；task conditions need 15 consecutive final control steps |
| `droid_039` | 通过 | 479 |
| `droid_040` | 试跑未通过 | table: folded_cloth_2；table: folded_cloth_1；task conditions need 15 consecutive final control steps |
| `droid_041` | 试跑未通过 | inside: orange_object；inside: blue_package；inside: dark_pen；task conditions need 15 consecutive final control steps |
| `droid_042` | 场景待确认 | 实拍末段马克笔仍在桌面，需确认中间操作和有效终点。 |
| `droid_043` | 通过 | 570 |
| `droid_044` | 通过 | 553 |
| `droid_045` | 通过 | 653 |
| `droid_046` | 试跑未通过 | grasp: blue_disc；task conditions need 15 consecutive final control steps |
| `droid_047` | 通过 | 625 |
| `droid_048` | 试跑未通过 | turn: clear_clamshell；task conditions need 15 consecutive final control steps |
| `droid_049` | 通过 | 701 |
| `droid_050` | 通过 | 569 |
| `droid_051` | 试跑未通过 | cloth_inside: pale_towel；task conditions need 15 consecutive final control steps |
| `droid_052` | 通过 | 290 |
| `droid_053` | 通过 | 1753 |
| `droid_054` | 试跑未通过 | 夹取鼠标时未能保持夹持。 |
| `droid_055` | 通过 | 471 |
| `droid_056` | 试跑未通过 | grasp: white_soft_item；task conditions need 15 consecutive final control steps |
| `droid_057` | 试跑未通过 | inside: white_towel；inside: green_marker；inside: yellow_towel；inside: masking_tape；task conditions need 15 consecutive final control steps |
| `droid_058` | 通过 | 260 |
| `droid_059` | 通过 | 577 |
| `droid_060` | 通过 | 311 |
| `droid_061` | 通过 | 493 |
| `droid_062` | 试跑未通过 | grasp: clear_plastic；task conditions need 15 consecutive final control steps |
| `droid_063` | 试跑未通过 | grasp: clear_zip_bag；task conditions need 15 consecutive final control steps |
| `droid_064` | 通过 | 451 |
| `droid_065` | 试跑未通过 | carry: blue_funnel；task conditions need 15 consecutive final control steps |
| `droid_066` | 通过 | 462 |
| `droid_067` | 通过 | 559 |
| `droid_068` | 通过 | 520 |
| `droid_069` | 通过 | 494 |
| `droid_070` | 通过 | 1238 |
| `droid_071` | 试跑未通过 | move: green_plush；task conditions need 15 consecutive final control steps |
| `droid_072` | 试跑未通过 | on: right_white_cloth；cloth_fold: blue_white_cloth；task conditions need 15 consecutive final control steps |
| `droid_073` | 试跑未通过 | missing milestone: cup_placed_first；inside: yellow_cup；on: red_bowl；task conditions need 15 consecutive final control steps |
| `droid_074` | 通过 | 659 |
| `droid_075` | 通过 | 521 |
| `droid_076` | 通过 | 381 |
| `droid_077` | 场景待确认 | 场景把透明软袋近似为开口浅盘，封口及袋内操作终点均未定义。 |
| `droid_078` | 通过 | 466 |
| `droid_079` | 通过 | 366 |
| `droid_080` | 场景待确认 | 演示只有 13 帧，画面没有显示长柄匙受到操作。 |
| `droid_081` | 通过 | 1788 |
| `droid_082` | 通过 | 1197 |
| `droid_083` | 通过 | 825 |
| `droid_084` | 场景待确认 | 演示在绿色玩具被抓取的中途结束，未显示结果。 |
| `droid_085` | 试跑未通过 | near: loose_fork；task conditions need 15 consecutive final control steps |
| `droid_086` | 通过 | 597 |
| `droid_087` | 通过 | 462 |
| `droid_088` | 通过 | 498 |
| `droid_089` | 试跑未通过 | table: clear_pot_lid；task conditions need 15 consecutive final control steps |
| `droid_090` | 通过 | 653 |
| `droid_091` | 试跑未通过 | cloth_inside: white_towel；task conditions need 15 consecutive final control steps |
| `droid_092` | 通过 | 452 |
| `droid_093` | 通过 | 417 |
| `droid_094` | 通过 | 521 |
| `droid_095` | 试跑未通过 | 当前轨迹未能将冷冻室门稳定拉开到目标角度。 |
| `droid_096` | 试跑未通过 | table: letter_tile_a；table: letter_tile_c；table: letter_tile_e；table: letter_tile_f；table: letter_tile_i；table: letter_tile_r；task conditions need 15 consecutive final control steps |
| `droid_097` | 试跑未通过 | inside: red_marker；task conditions need 15 consecutive final control steps |
| `droid_098` | 试跑未通过 | table: wood_spatula；task conditions need 15 consecutive final control steps |
| `droid_099` | 通过 | 1930 |
| `droid_100` | 试跑未通过 | missing milestone: grains_moved_with_tool；task conditions need 15 consecutive final control steps |
