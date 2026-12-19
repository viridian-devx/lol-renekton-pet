# -*- coding: utf-8 -*-
"""雷克顿（荒漠屠夫）官方国服原版中配台词库（100% 与本地客户端提取音频逐句校对）。"""

# 每条记录: (clip_id) -> (显示台词, 备注1, 备注2)  [对应 assets/audio/vo_<clip_id>.ogg 或 .wav]
QUOTE_CLIPS = {
    # 选人 / 登场 (官方 choose_58.ogg)
    "spawn_1": ("所有人都得死！", "zh_CN", "choose"),

    # 攻击 / 普攻 / W 摧毁文件 (Attack2DGeneral)
    "atk_pieces": ("我会把他们碎尸万段！", "zh_CN", "attack"),
    "atk_bathe": ("沐浴他们的血液吧！", "zh_CN", "attack"),
    "atk_jaws": ("拥抱死亡的血盆大口吧！", "zh_CN", "attack"),
    "atk_meat": ("白肉，黑肉，都是好肉。", "zh_CN", "attack"),
    "atk_cut": ("砍翻他们！", "zh_CN", "attack"),
    "atk_pain": ("没有痛楚，就太过分了！", "zh_CN", "attack"),
    "atk_carnage": ("屠杀！屠杀！", "zh_CN", "attack"),

    # 移动 / 待机 / 准备斩击 (Move2DStandard)
    "mv_chaos": ("混乱将随后而至。", "zh_CN", "move"),
    "mv_stop": ("没有什么可以阻止我了！", "zh_CN", "move"),
    "mv_nasus": ("内瑟斯，不会永远地从我的手心里逃脱的！", "zh_CN", "move"),
    "mv_block": ("谁是砧板上的下一块肉？", "zh_CN", "move"),
    "mv_havoc": ("迎接浩劫吧！", "zh_CN", "move"),
    "mv_brutal": ("挥霍残忍吧！", "zh_CN", "move"),
    "mv_destroy": ("毁灭来临了！", "zh_CN", "move"),
    "mv_endless": ("屠杀，永不终结！", "zh_CN", "move"),
    "mv_retreat": ("没有退路了。", "zh_CN", "move"),

    # 初次移动 (Move2DFirst)
    "fst_pain": ("他们会感受到无法想象的痛苦。", "zh_CN", "first_move"),
    "fst_tear": ("撕碎他们脆弱的躯体！", "zh_CN", "first_move"),
    "fst_start": ("开始制造痛楚吧！", "zh_CN", "first_move"),
    "fst_suffer": ("所有人都将遭受我所受的痛苦！", "zh_CN", "first_move"),
    "fst_slaughter": ("屠戮他们！", "zh_CN", "first_move"),

    # R 终极统治 (RenektonReignOfTheTyrant_cast3D)
    "r_pain": ("你们将知道什么是痛苦！", "zh_CN", "r_ult"),
    "r_guts": ("我要取出你们所有人的内脏！", "zh_CN", "r_ult"),
    "r_world": ("我要让世界分崩离析！", "zh_CN", "r_ult"),
    "r_none": ("我不会留下任何活口！", "zh_CN", "r_ult"),
    "r_roar": ("吼——！！！", "zh_CN", "r_ult"),

    # Q / E 战吼
    "q_roar_1": ("喝啊啊啊！", "zh_CN", "q_cast"),
    "q_roar_2": ("碎吧！", "zh_CN", "q_cast"),
    "e_roar_1": ("冲啊！", "zh_CN", "e_cast"),
    "e_roar_2": ("嘿哈！", "zh_CN", "e_cast"),

    # 特殊互动 / 彩蛋 / 五杀 / 嘲讽 / 笑话 / 大笑
    "nasus_lock": ("你应该把我锁得更严实点儿，内瑟斯。", "zh_CN", "nasus"),
    "nasus_traitor": ("你不是我的兄弟，叛徒！", "zh_CN", "nasus"),
    "taunt_1": ("你们还是把自己身上的碎肉找齐之后，哼哼，再来吧。", "zh_CN", "taunt"),
    "joke_1": ("哦，有人挂在我的牙齿上吗？", "zh_CN", "joke"),
    "penta_1": ("鲜血的海洋！", "zh_CN", "penta"),
    "laugh_1": ("哈哈哈哈哈！", "zh_CN", "laugh"),
    "laugh_2": ("哼哼……哈哈哈！", "zh_CN", "laugh"),

    # 纯提示性字幕 (不播放错误语音)
    "hover_hint": ("把那破文件扔到我的砧板上！", "hint", "ui"),
    "cancel_hint": ("算它走运……下次一定切碎它！", "hint", "ui"),
    "sleep_hint": ("呼……内瑟斯……别跑……", "hint", "ui"),
}

CATEGORIES = {
    "spawn": ["spawn_1"],
    "w_ready": ["mv_block", "fst_start", "fst_tear"],
    "w_destroy": ["atk_pieces", "atk_cut", "atk_bathe", "atk_jaws", "atk_pain", "fst_tear"],
    "w_empowered": ["atk_carnage", "mv_endless", "atk_pieces", "fst_slaughter"],
    "w_batch": ["penta_1"],
    "w_hover": ["hover_hint"],
    "w_cancel": ["cancel_hint"],
    "q_spin": ["q_roar_1", "q_roar_2", "atk_cut"],
    "e_dash": ["e_roar_1", "e_roar_2", "mv_retreat"],
    "r_ult": ["r_pain", "r_guts", "r_world", "r_none", "r_roar"],
    "taunt": ["taunt_1", "nasus_traitor"],
    "joke": ["joke_1", "atk_meat"],
    "laugh": ["laugh_1", "laugh_2"],
    "idle": [
        "mv_chaos", "mv_stop", "mv_nasus", "mv_block", "mv_havoc",
        "mv_brutal", "mv_destroy", "mv_endless", "mv_retreat",
        "nasus_lock", "fst_pain", "fst_suffer",
    ],
    "click": ["mv_block", "atk_meat", "fst_start", "nasus_lock", "nasus_traitor"],
    "drag": ["nasus_lock", "nasus_traitor", "r_roar"],
    "sleep": ["sleep_hint"],
    "wake": ["mv_stop", "mv_chaos", "r_roar"],
}
