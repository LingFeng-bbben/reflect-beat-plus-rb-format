samples/ — 合成示例（不含任何真实歌曲数据）

运行 `python make_samples.py` 会生成两个合成文件：

example_note_bas.rbff
    60 字节的合成 RBFF（版本 13，BPM 150，时长 60000 ms，0 个音符）：
      52 42 46 46        "RBFF"
      0d 00 00 00        版本 13（u32 LE）
      00 ... 00          保留
      00 00 16 43        150.0f（BPM，f32 LE）
      60 ea 00           60000 ms（3 字节 LE）
      ...                计数全 0，后接 16 字节空记录区

example_info.plist
    合成的 info 元数据（Example Song / Example Artist / ID 123456789）。

真实歌曲包不包含在本仓库中。
