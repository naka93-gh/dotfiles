import { atom, read, update } from 'claude-code'
import type { EngineInterface } from 'claude-code'

import type { Flow, FlowProgress, ReviewCounts } from '../types'
import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const progress = atom({ plugin: 'layout', key: 'progress' } as const, null, {
  shape: 'progress-3',
})
const separators = atom(
  { plugin: 'layout', key: 'separators' } as const,
  {},
  { shape: 'separators-1' },
)

export const STAGES: Record<Flow, readonly string[]> = {
  task: ['修正', '検証', 'レビュー', 'サマリー'],
  'agent-flow': ['要件の確認', 'プラン', '実装', 'レビュー', 'レポート'],
}
export const DONE = '完了'
export const PROGRESS_TOOL = 'mcp__layout__flow_progress'
export const PANE_ID = 'flow'

/**
 * スキル名が進み具合を表示する対象のフローかを判定する
 *
 * @param name - スキル名
 * @returns 対象のフローならtrue
 */
export const isFlow = (name: unknown): name is Flow =>
  name === 'task' || name === 'agent-flow'

/**
 * レビューの指摘の件数として正しい値かを判定する
 *
 * @param value - flow_progressツールのreview引数
 * @returns 正しい値ならtrue
 */
const isReviewCounts = (value: unknown): value is ReviewCounts => {
  if (typeof value !== 'object' || value === null) {
    return false
  }

  const { high, mid, low } = value as Record<string, unknown>

  return [high, mid, low].every(n => typeof n === 'number' && n >= 0)
}

/**
 * ツールの引数を検証し、進み具合に変換する
 *
 * @param args - flow_progressツールの引数
 * @param current - 今の進み具合
 * @param now - 現在時刻
 * @returns 進み具合
 *   フローに無い段階のときはnull
 */
export const toProgress = (
  args: Record<string, unknown>,
  current: FlowProgress | null,
  now: number,
): FlowProgress | null => {
  const { flow, stage, detail, review } = args
  if (!isFlow(flow) || typeof stage !== 'string') {
    return null
  }
  if (stage !== DONE && !STAGES[flow].includes(stage)) {
    return null
  }

  const isSameFlow = current?.flow === flow
  const reviewCounts = isReviewCounts(review)
    ? review
    : isSameFlow
      ? current.review
      : undefined

  return {
    flow,
    stage,
    startedAt: isSameFlow ? current.startedAt : now,
    ...(typeof detail === 'string' && detail !== '' ? { detail } : {}),
    ...(reviewCounts === undefined ? {} : { review: reviewCounts }),
  }
}

/**
 * 段階が変わった位置に区切り線を挿入する
 *
 * @param $ - エンジンのインターフェース
 * @param label - 区切り線に出す段階名
 * @param now - 現在時刻
 */
async function placeSeparator(
  $: EngineInterface,
  label: string,
  now: number,
): Promise<void> {
  const id = `stage-${Math.floor(now)}`
  await update($, separators, map => ({ ...map, [id]: label }))
  await $.ui.place({ id })
}

/**
 * 進み具合を報告するflow_progressツールを登録する
 *
 * @param $ - エンジンのインターフェース
 */
export async function registerProgressTool($: EngineInterface): Promise<void> {
  await $.tool.register({
    name: 'flow_progress',
    description:
      '/taskと/agent-flowの段階が変わったとき、その段階を入力欄の上の帯に表示する。作業を終えたらstageに「完了」を渡す',
    inputSchema: {
      type: 'object',
      properties: {
        flow: { type: 'string', enum: ['task', 'agent-flow'] },
        stage: {
          type: 'string',
          enum: [...new Set([...STAGES.task, ...STAGES['agent-flow'], DONE])],
        },
        detail: {
          type: 'string',
          description: '段階の補足（例: 2回目、ステップ2/4、承認待ち）',
        },
        review: {
          type: 'object',
          description: 'レビューの指摘の件数。レビューを受けたときに渡す',
          properties: {
            high: { type: 'integer', minimum: 0 },
            mid: { type: 'integer', minimum: 0 },
            low: { type: 'integer', minimum: 0 },
          },
          required: ['high', 'mid', 'low'],
          additionalProperties: false,
        },
      },
      required: ['flow', 'stage'],
      additionalProperties: false,
    },
    isDeferred: false,
  })
}

/**
 * 完了したフローの進み具合を削除する
 *
 * @param $ - エンジンのインターフェース
 */
export async function clearDoneProgress($: EngineInterface): Promise<void> {
  const current = await read($, progress)
  if (current?.stage === DONE) {
    await update($, progress, () => null)
  }
}

/**
 * flow_progressツールの実行と、スキルの起動でフローを始めるフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerFlow = (on: On): void => {
  // 段階を帯に出すだけで外部に作用しないため、毎回の許可確認を省く
  on('tool.check', { tool: PROGRESS_TOOL }, () => ({ decision: 'allow' }))

  on('tool.run', { tool: PROGRESS_TOOL }, async ($, e) => {
    const now = await $.clock.now()
    const current = await read($, progress)
    const reported = toProgress(e, current, now)
    if (reported === null) {
      return { deny: 'flowとstageの組み合わせが不正です' }
    }

    await update($, progress, () => reported)
    if (current?.flow !== reported.flow || current.stage !== reported.stage) {
      await placeSeparator($, reported.stage, now)
    }

    return { result: 'ok' }
  })

  // 最初の段階はClaudeの報告を待たず、スキルの起動で表示する
  on('skill.prompt', async ($, e, next) => {
    const flow = e.skill
    const stage = isFlow(flow) ? STAGES[flow][0] : undefined
    if (isFlow(flow) && stage !== undefined) {
      const startedAt = await $.clock.now()
      await update($, progress, () => ({ flow, stage, startedAt }))
      await placeSeparator($, stage, startedAt)
      void $.ui.open({ id: PANE_ID, title: '進行' })
    }

    return next(e)
  })
}
