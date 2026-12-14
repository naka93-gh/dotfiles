import { atom, update } from 'claude-code'
import type {
  EngineInterface,
  SessionMeasureInput,
  SessionRateLimit,
  Timer,
} from 'claude-code'

import type { Usage } from '../types'
import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const clock = atom(
  { plugin: 'layout', key: 'clock' } as const,
  { busySince: null, now: 0 },
  { shape: 'clock-1' },
)
const usage = atom({ plugin: 'layout', key: 'usage' } as const, null, {
  shape: 'usage-1',
})

// 帯の再描画は1秒に10回が上限のため、それより細かくしない
export const TICK_MS = 100

/**
 * 計測結果を帯に表示する使用状況に変換する
 *
 * @param contextPercent - コンテキストの使用率
 * @param rateLimits - 利用上限の各ウィンドウ
 * @returns 使用状況
 */
const toUsage = (
  contextPercent: number | undefined,
  rateLimits: readonly SessionRateLimit[],
): Usage => ({
  contextPercent,
  rateLimits: rateLimits.map(({ kind, percentUsed, resetsAt }) => ({
    kind,
    percentUsed,
    resetsAt,
  })),
})

/**
 * セッションの開始時点のコンテキストと利用上限を読み込む
 *
 * @param $ - エンジンのインターフェース
 */
export async function loadUsage($: EngineInterface): Promise<void> {
  const { context, rateLimits } = await $.session.usage()
  await update($, usage, () => toUsage(context.percent, rateLimits))
}

/**
 * 計測されたコンテキストと利用上限で状態を更新する
 *
 * @param $ - エンジンのインターフェース
 * @param e - session.measureの入力
 */
export async function measureUsage(
  $: EngineInterface,
  e: SessionMeasureInput,
): Promise<void> {
  await update($, usage, () => toUsage(e.context.percent, e.rateLimits))
}

/**
 * 作業中の時刻を更新するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerUsage = (on: On): void => {
  let ticker: Timer | undefined

  // スピナーと経過時間を動かすため、作業中だけ時刻を進めて帯を描き直させる
  on('session.state', async ($, e, next) => {
    const now = await $.clock.now()

    if (e.status === 'busy') {
      await update($, clock, c => ({ busySince: c.busySince ?? now, now }))
      ticker ??= $.clock.every(TICK_MS, async () => {
        const tickedAt = await $.clock.now()
        await update($, clock, c => ({ ...c, now: tickedAt }))
      })
    } else {
      ticker?.cancel()
      ticker = undefined
      await update($, clock, () => ({ busySince: null, now }))
    }

    return next(e)
  })
}
