# 铁路货运多跳中转寻径运行维护

`api` 承担业务事务，`gateway` 只转发 JSON 接口。`project` 每两秒从上次提交水位开始累计新增与更新，`audit` 每六秒验证数据库和各表最新版本，`snapshot` 每十五秒生成并替换经校验的备份。`GET /status` 显示各自处理到的版本日志序号。刚写入时短暂落后属正常现象。

本地使用 `python3 -m app job audit` 做一次校验，`python3 -m app job snapshot` 生成与数据库同目录的 `.backup` 文件。恢复前停止所有写入，保留原库和日志，把备份复制到一个新的数据库文件，例如 `data/restored.db`。运行 `python3 -m app --db data/restored.db job audit` 通过后，再指向新库启动。不要在运行期间替换 SQLite 文件。单机 WAL 需要支持文件锁的本地存储。

演示包含 occupied_yard, timetable_changed。出现 422 应结合业务输入和上游最新记录修正，409 表示版本或请求号冲突，不能直接覆盖。503 应检查存储锁与可写空间。调用方应保留原请求号重试网络超时。每次写入先取得写锁，同一命令造成的多表更新和回执共同提交。适用于小规模内部业务，候选集在内存计算，不支持多主跨机写入。
