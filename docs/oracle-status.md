# Isaac Sim Oracle 验收

每条通过的参考轨迹在第 1 组服务器的 Isaac Sim 5.1 中从初始状态执行并经过物理判分。
待验证 14 项，试跑未通过 58 项，通过 24 项，场景待确认 4 项。


| 任务 | 状态 | 步数或判分依据 |
| --- | --- | --- |
| `droid_001` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_002` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_003` | 试跑未通过 | inside: green_sachet；task conditions need 15 consecutive final control steps |
| `droid_004` | 试跑未通过 | inside: chips；task conditions need 15 consecutive final control steps |
| `droid_005` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_006` | 通过 | 513 |
| `droid_007` | 试跑未通过 | table: teal_pen；task conditions need 15 consecutive final control steps |
| `droid_008` | 通过 | 581 |
| `droid_009` | 通过 | 587 |
| `droid_010` | 通过 | 619 |
| `droid_011` | 试跑未通过 | move: frying_pan；task conditions need 15 consecutive final control steps |
| `droid_012` | 试跑未通过 | inside: glass；task conditions need 15 consecutive final control steps |
| `droid_013` | 试跑未通过 | on: glass_lid；task conditions need 15 consecutive final control steps |
| `droid_014` | 试跑未通过 | on: black_object；task conditions need 15 consecutive final control steps |
| `droid_015` | 试跑未通过 | grasp: gray_cloth；task conditions need 15 consecutive final control steps |
| `droid_016` | 试跑未通过 | on: clear_container；task conditions need 15 consecutive final control steps |
| `droid_017` | 通过 | 575 |
| `droid_018` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_019` | 试跑未通过 | move: blue_cloth；task conditions need 15 consecutive final control steps |
| `droid_020` | 通过 | 601 |
| `droid_021` | 试跑未通过 | table: black_lid；task conditions need 15 consecutive final control steps |
| `droid_022` | 通过 | 599 |
| `droid_023` | 通过 | 869 |
| `droid_024` | 试跑未通过 | joint: left_switch_toggle_joint；task conditions need 15 consecutive final control steps |
| `droid_025` | 试跑未通过 | inside: tissues；task conditions need 15 consecutive final control steps |
| `droid_026` | 试跑未通过 | inside: middle_fork；task conditions need 15 consecutive final control steps |
| `droid_027` | 试跑未通过 | inside: cable；task conditions need 15 consecutive final control steps |
| `droid_028` | 通过 | 583 |
| `droid_029` | 试跑未通过 | on: white_book；task conditions need 15 consecutive final control steps |
| `droid_030` | 通过 | 575 |
| `droid_031` | 试跑未通过 | table: beige_sink_insert；task conditions need 15 consecutive final control steps |
| `droid_032` | 试跑未通过 | missing milestone: object_lifted；task conditions need 15 consecutive final control steps |
| `droid_033` | 试跑未通过 | near: striped_package；task conditions need 15 consecutive final control steps |
| `droid_034` | 通过 | 671 |
| `droid_035` | 通过 | 599 |
| `droid_036` | 试跑未通过 | on: gray_towel；task conditions need 15 consecutive final control steps |
| `droid_037` | 试跑未通过 | grasp: white_sheet；task conditions need 15 consecutive final control steps |
| `droid_038` | 试跑未通过 | grasp: white_tissue；task conditions need 15 consecutive final control steps |
| `droid_039` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_040` | 试跑未通过 | table: folded_cloth_2；table: folded_cloth_1；task conditions need 15 consecutive final control steps |
| `droid_041` | 试跑未通过 | inside: orange_object；inside: blue_package；inside: dark_pen；task conditions need 15 consecutive final control steps |
| `droid_042` | 场景待确认 | 实拍末段马克笔仍在桌面，需确认中间操作和有效终点。 |
| `droid_043` | 通过 | 570 |
| `droid_044` | 试跑未通过 | missing milestone: piece_over_cup；table: brown_folded_piece；task conditions need 15 consecutive final control steps |
| `droid_045` | 通过 | 653 |
| `droid_046` | 试跑未通过 | grasp: blue_disc；task conditions need 15 consecutive final control steps |
| `droid_047` | 通过 | 625 |
| `droid_048` | 试跑未通过 | turn: clear_clamshell；task conditions need 15 consecutive final control steps |
| `droid_049` | 试跑未通过 | missing milestone: grains_moved_with_tool；task conditions need 15 consecutive final control steps |
| `droid_050` | 通过 | 569 |
| `droid_051` | 试跑未通过 | cloth_inside: pale_towel；task conditions need 15 consecutive final control steps |
| `droid_052` | 试跑未通过 | grasp: steel_pot；task conditions need 15 consecutive final control steps |
| `droid_053` | 试跑未通过 | missing milestone: tap_cycled_then_spoon_placed；inside: spoon；joint: faucet_lever_joint；task conditions need 15 consecutive final control steps |
| `droid_054` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_055` | 试跑未通过 | inside: highlighter；task conditions need 15 consecutive final control steps |
| `droid_056` | 试跑未通过 | grasp: white_soft_item；task conditions need 15 consecutive final control steps |
| `droid_057` | 试跑未通过 | inside: white_towel；inside: green_marker；inside: yellow_towel；inside: masking_tape；task conditions need 15 consecutive final control steps |
| `droid_058` | 试跑未通过 | joint: keyboard_key_joint；task conditions need 15 consecutive final control steps |
| `droid_059` | 通过 | 577 |
| `droid_060` | 试跑未通过 | missing milestone: button_pressed；task conditions need 15 consecutive final control steps |
| `droid_061` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_062` | 试跑未通过 | grasp: clear_plastic；task conditions need 15 consecutive final control steps |
| `droid_063` | 试跑未通过 | grasp: clear_zip_bag；task conditions need 15 consecutive final control steps |
| `droid_064` | 试跑未通过 | turn: remote；task conditions need 15 consecutive final control steps |
| `droid_065` | 试跑未通过 | carry: blue_funnel；task conditions need 15 consecutive final control steps |
| `droid_066` | 通过 | 462 |
| `droid_067` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_068` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_069` | 试跑未通过 | table: small_lid；task conditions need 15 consecutive final control steps |
| `droid_070` | 通过 | 1238 |
| `droid_071` | 试跑未通过 | move: green_plush；task conditions need 15 consecutive final control steps |
| `droid_072` | 试跑未通过 | on: right_white_cloth；cloth_fold: blue_white_cloth；task conditions need 15 consecutive final control steps |
| `droid_073` | 试跑未通过 | missing milestone: cup_placed_first；inside: yellow_cup；on: red_bowl；task conditions need 15 consecutive final control steps |
| `droid_074` | 试跑未通过 | table: banana；task conditions need 15 consecutive final control steps |
| `droid_075` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_076` | 试跑未通过 | move: clear_cup；task conditions need 15 consecutive final control steps |
| `droid_077` | 场景待确认 | 场景把透明软袋近似为开口浅盘，封口及袋内操作终点均未定义。 |
| `droid_078` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_079` | 通过 | 366 |
| `droid_080` | 场景待确认 | 演示只有 13 帧，画面没有显示长柄匙受到操作。 |
| `droid_081` | 试跑未通过 | inside: dark_package；inside: green_sponge；inside: orange_wrapper；task conditions need 15 consecutive final control steps |
| `droid_082` | 试跑未通过 | missing milestone: tap_centered_then_opened；joint: faucet_joint；joint: faucet_lever_joint；task conditions need 15 consecutive final control steps |
| `droid_083` | 通过 | 825 |
| `droid_084` | 场景待确认 | 演示在绿色玩具被抓取的中途结束，未显示结果。 |
| `droid_085` | 试跑未通过 | near: loose_fork；task conditions need 15 consecutive final control steps |
| `droid_086` | 试跑未通过 | move: orange_toy_fruit；task conditions need 15 consecutive final control steps |
| `droid_087` | 通过 | 462 |
| `droid_088` | 通过 | 498 |
| `droid_089` | 试跑未通过 | table: clear_pot_lid；task conditions need 15 consecutive final control steps |
| `droid_090` | 通过 | 653 |
| `droid_091` | 试跑未通过 | cloth_inside: white_towel；task conditions need 15 consecutive final control steps |
| `droid_092` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_093` | 试跑未通过 | table: metal_pot；task conditions need 15 consecutive final control steps |
| `droid_094` | 试跑未通过 | joint: faucet_joint；task conditions need 15 consecutive final control steps |
| `droid_095` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_096` | 试跑未通过 | table: letter_tile_a；table: letter_tile_c；table: letter_tile_e；table: letter_tile_f；table: letter_tile_i；table: letter_tile_r；task conditions need 15 consecutive final control steps |
| `droid_097` | 试跑未通过 | inside: red_marker；task conditions need 15 consecutive final control steps |
| `droid_098` | 试跑未通过 | table: wood_spatula；task conditions need 15 consecutive final control steps |
| `droid_099` | 待验证 | 缺少通过实测的动作轨迹 |
| `droid_100` | 试跑未通过 | missing milestone: grains_moved_with_tool；task conditions need 15 consecutive final control steps |
