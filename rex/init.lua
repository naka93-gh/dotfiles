-- Rexの標準に無いGhosttyの標準キーだけを足している
-- 他のキーは同じ動作が標準で割り当て済み

-- Ghosttyの量は10pxだがRexのamountは割合なので、標準値（5%）のままにしている
rex.bind("ctrl+cmd+left", "pane.resize", { direction = "left" })
rex.bind("ctrl+cmd+right", "pane.resize", { direction = "right" })
rex.bind("ctrl+cmd+up", "pane.resize", { direction = "up" })
rex.bind("ctrl+cmd+down", "pane.resize", { direction = "down" })

rex.bind("ctrl+cmd+=", "pane.balance")
