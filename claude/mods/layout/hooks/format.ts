import type { Color } from 'claude-code'

import type { RateLimit } from '../types'

/**
 * 使用率に応じたゲージの色を返却する
 *
 * @param percent - 使用率
 * @returns ゲージの色
 */
export const colorOf = (percent: number): Color => {
  if (percent >= 90) {
    return 'error'
  }
  if (percent >= 80) {
    return 'warning'
  }

  return 'success'
}

/**
 * 数値を2桁にゼロ埋めする
 *
 * @param n - 数値
 * @returns 2桁の文字列
 */
export const pad = (n: number): string => String(n).padStart(2, '0')

/**
 * 経過時間を表示用の文字列に変換する
 *
 * @param ms - 経過時間（ミリ秒）
 * @returns 例: 1:24、1:02:03
 */
export const formatElapsed = (ms: number): string => {
  const total = Math.max(0, Math.floor(ms / 1000))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60

  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}

/**
 * 利用上限の名前を短い表記に変換する
 *
 * @param kind - 利用上限のウィンドウの種類
 * @returns 例: 5h、7d
 */
export const labelOf = (kind: string): string => {
  if (kind === 'five_hour') {
    return '5h'
  }
  if (kind === 'seven_day') {
    return '7d'
  }

  return kind
}

/**
 * 利用上限のリセット時刻を表示用の文字列に変換する
 *
 * @param limit - 利用上限のウィンドウ
 * @returns 例: ↻14:00、↻12/18
 *   リセット時刻が無いときは空文字
 */
export const formatReset = ({ kind, resetsAt }: RateLimit): string => {
  if (resetsAt === undefined) {
    return ''
  }

  const at = new Date(resetsAt)

  return kind === 'five_hour'
    ? ` ↻${pad(at.getHours())}:${pad(at.getMinutes())}`
    : ` ↻${at.getMonth() + 1}/${at.getDate()}`
}

/**
 * ゲージの塗りつぶすセル数を算出する
 *
 * @param ratio - 割合（0〜1）
 * @param width - ゲージのセル数
 * @returns 塗りつぶすセル数
 */
export const filledCells = (ratio: number, width: number): number =>
  Math.min(width, Math.max(0, Math.round(ratio * width)))

/**
 * 文字列の行数をカウントする
 *
 * @param text - 対象の文字列
 * @returns 行数
 *   空文字のときは0
 *   末尾の改行は行の終わりとして扱い、その後ろを1行と数えない
 */
export const countLines = (text: unknown): number =>
  typeof text === 'string' && text !== ''
    ? text.replace(/\n$/, '').split('\n').length
    : 0
