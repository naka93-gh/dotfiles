import { atom, read, update } from 'claude-code'
import type {
  EngineInterface,
  SessionMeasureInput,
  ToolCallInput,
  ToolCallResult,
} from 'claude-code'

import type { TurnStat } from '../types'
import { formatElapsed } from './format'
import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const turns = atom({ plugin: 'layout', key: 'turns' } as const, [], {
  shape: 'turns-1',
})
const usage = atom({ plugin: 'layout', key: 'usage' } as const, null, {
  shape: 'usage-1',
})

const KEPT_TURNS = 50
// 描画される行はターンの識別子を持たないため、modが測った時間と近いものを同じターンとみなす
const MATCH_TOLERANCE_MS = 2000
const COMMIT_COMMAND = /\bgit\s+commit\b/

let startedAt = 0
let tools = 0
let commits = 0
let contextAtStart: number | undefined

/**
 * ターンの集計を開始する
 *
 * @param $ - エンジンのインターフェース
 */
export async function startTurn($: EngineInterface): Promise<void> {
  startedAt = await $.clock.now()
  tools = 0
  commits = 0
  contextAtStart = (await read($, usage))?.contextPercent
}

/**
 * メインの会話のツールの呼び出しとcommitを集計する
 *
 * @param e - tool.callの入力
 * @param ran - ツールの実行結果
 */
export const countToolCall = (e: ToolCallInput, ran: ToolCallResult): void => {
  if (e.agentId !== undefined) {
    return
  }

  tools += 1
  if (
    e.tool === 'Bash' &&
    COMMIT_COMMAND.test(e.command) &&
    ran.deny === undefined &&
    ran.isError !== true
  ) {
    commits += 1
  }
}

/**
 * ターンの集計を確定して保存する
 *
 * @param $ - エンジンのインターフェース
 */
export async function completeTurn($: EngineInterface): Promise<void> {
  const durationMs = (await $.clock.now()) - startedAt
  const stat: TurnStat = { durationMs, tools, commits, contextDelta: null }
  await update($, turns, list => [...list, stat].slice(-KEPT_TURNS))
}

/**
 * 直前のターンの集計に、コンテキストの増分を追加する
 *
 * コンテキストの使用率はターンの後に計測されるため、集計を確定した後に追加する
 *
 * @param $ - エンジンのインターフェース
 * @param e - session.measureの入力
 */
export async function addContextDelta(
  $: EngineInterface,
  e: SessionMeasureInput,
): Promise<void> {
  const percent = e.context.percent
  if (
    !e.changed.includes('context') ||
    percent === undefined ||
    contextAtStart === undefined
  ) {
    return
  }

  const delta = percent - contextAtStart
  await update($, turns, list =>
    list.map((turn, i) =>
      i === list.length - 1 && turn.contextDelta === null
        ? { ...turn, contextDelta: delta }
        : turn,
    ),
  )
}

/**
 * 行の時間に最も近いターンの集計を検索する
 *
 * @param list - ターンの集計の一覧
 * @param durationMs - 行が表示しているターンの時間
 * @returns ターンの集計
 *   許容範囲に無いときはundefined
 */
const findTurn = (
  list: readonly TurnStat[],
  durationMs: number,
): TurnStat | undefined =>
  list
    .filter(turn => Math.abs(turn.durationMs - durationMs) <= MATCH_TOLERANCE_MS)
    .sort(
      (a, b) =>
        Math.abs(a.durationMs - durationMs) - Math.abs(b.durationMs - durationMs),
    )[0]

/**
 * ターンを閉じる行に、時間・ツールの回数・コンテキストの増分・commit数を表示するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerTurn = (on: On): void => {
  on('ui.render', { component: 'TurnDuration' }, async ($, e, next) => {
    const turn = findTurn(await read($, turns), e.props.durationMs)
    if (turn === undefined) {
      return next(e)
    }

    const { Text } = $.ui.resolve(e)
    const parts = [
      `⏱ ${formatElapsed(e.props.durationMs)}`,
      `ツール${turn.tools}回`,
      turn.contextDelta === null
        ? undefined
        : `ctx ${turn.contextDelta >= 0 ? '+' : ''}${turn.contextDelta}%`,
      turn.commits > 0 ? `commit ${turn.commits}` : undefined,
    ].filter(part => part !== undefined)

    return <Text dimColor>{parts.join(' · ')}</Text>
  })
}
