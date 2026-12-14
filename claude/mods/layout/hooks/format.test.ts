import { describe, expect, test } from 'claude-code/testing'

import {
  colorOf,
  countLines,
  filledCells,
  formatElapsed,
  formatReset,
  labelOf,
  pad,
} from './format'

describe('colorOf', () => {
  test('80%未満のとき成功の色を返却する', () => {
    expect(colorOf(79)).toBe('success')
  })

  test('80%以上90%未満のとき警告の色を返却する', () => {
    expect(colorOf(80)).toBe('warning')
    expect(colorOf(89)).toBe('warning')
  })

  test('90%以上のときエラーの色を返却する', () => {
    expect(colorOf(90)).toBe('error')
  })
})

describe('pad', () => {
  test('1桁のとき先頭を0で埋めた文字列を返却する', () => {
    expect(pad(5)).toBe('05')
  })

  test('2桁のときそのままの文字列を返却する', () => {
    expect(pad(12)).toBe('12')
  })
})

describe('formatElapsed', () => {
  test('1時間未満のとき分:秒を返却する', () => {
    expect(formatElapsed(84_000)).toBe('1:24')
  })

  test('1時間以上のとき時:分:秒を返却する', () => {
    expect(formatElapsed(3_723_000)).toBe('1:02:03')
  })

  test('1秒未満の端数があるとき切り捨てた値を返却する', () => {
    expect(formatElapsed(1_999)).toBe('0:01')
  })

  test('負の値のとき0:00を返却する', () => {
    expect(formatElapsed(-500)).toBe('0:00')
  })
})

describe('labelOf', () => {
  test('five_hourのとき5hを返却する', () => {
    expect(labelOf('five_hour')).toBe('5h')
  })

  test('seven_dayのとき7dを返却する', () => {
    expect(labelOf('seven_day')).toBe('7d')
  })

  test('未知の種類のときそのままの名前を返却する', () => {
    expect(labelOf('opus_weekly')).toBe('opus_weekly')
  })
})

describe('formatReset', () => {
  // オフセットの無い日時はローカル時刻として解釈されるため、実行環境のタイムゾーンに依存しない
  const resetsAt = '2026-12-18T14:05:00'

  test('リセット時刻なしのとき空文字を返却する', () => {
    expect(formatReset({ kind: 'five_hour', percentUsed: 0 })).toBe('')
  })

  test('five_hourのとき時:分を返却する', () => {
    expect(formatReset({ kind: 'five_hour', percentUsed: 0, resetsAt })).toBe(
      ' ↻14:05',
    )
  })

  test('five_hour以外のとき月/日を返却する', () => {
    expect(formatReset({ kind: 'seven_day', percentUsed: 0, resetsAt })).toBe(
      ' ↻12/18',
    )
  })
})

describe('filledCells', () => {
  test('割合が範囲内のとき四捨五入したセル数を返却する', () => {
    expect(filledCells(0.42, 10)).toBe(4)
    expect(filledCells(0.45, 10)).toBe(5)
  })

  test('割合が1を超えるときゲージの幅を返却する', () => {
    expect(filledCells(1.5, 10)).toBe(10)
  })

  test('割合が負のとき0を返却する', () => {
    expect(filledCells(-0.1, 10)).toBe(0)
  })
})

describe('countLines', () => {
  test('改行を含むとき行数を返却する', () => {
    expect(countLines('a\nb\nc')).toBe(3)
  })

  test('末尾が改行のとき改行の後ろを数えない行数を返却する', () => {
    expect(countLines('a\nb\n')).toBe(2)
  })

  test('空文字のとき0を返却する', () => {
    expect(countLines('')).toBe(0)
  })

  test('undefinedのとき0を返却する', () => {
    expect(countLines(undefined)).toBe(0)
  })
})
