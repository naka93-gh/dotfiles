import { atom, read, update } from 'claude-code'
import type { EngineInterface, ToolCallInput } from 'claude-code'

import type { FileChange } from '../types'
import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const git = atom({ plugin: 'layout', key: 'git' } as const, null, {
  shape: 'git-1',
})

const CHANGING_TOOLS = new Set(['Edit', 'Write', 'NotebookEdit', 'Bash'])

/**
 * `git diff --numstat`の出力を、ファイルごとの増減に変換する
 *
 * @param stdout - `git diff --numstat`の出力
 * @returns ファイルごとの増減
 */
const parseNumstat = (stdout: string): FileChange[] =>
  stdout
    .split('\n')
    .filter(line => line !== '')
    .map(line => {
      const [added = '0', removed = '0', path = ''] = line.split('\t')

      // バイナリファイルは増減の行数が「-」で出力される
      return {
        path,
        added: added === '-' ? 0 : Number(added),
        removed: removed === '-' ? 0 : Number(removed),
      }
    })

/**
 * 作業ディレクトリのブランチ名と変更を取得し、状態を更新する
 *
 * @param $ - エンジンのインターフェース
 */
export async function refreshGit($: EngineInterface): Promise<void> {
  const branch = await $.process.run(['git', 'branch', '--show-current'])
  if (branch.exitCode !== 0) {
    await update($, git, () => null)
    return
  }

  const status = await $.process.run(['git', 'status', '--porcelain'])
  // 最初のcommitより前はHEADが無く失敗するため、そのときは増減を空にする
  const diff = await $.process.run(['git', 'diff', '--numstat', 'HEAD'])

  await update($, git, () => ({
    branch: branch.stdout.trim(),
    uncommitted: status.stdout.split('\n').filter(line => line !== '').length,
    changes: diff.exitCode === 0 ? parseNumstat(diff.stdout) : [],
  }))
}

/**
 * ツールの呼び出しがファイルを変更しうるかを判定する
 *
 * @param e - tool.callの入力
 * @returns メインの会話で、ファイルを変更しうるツールならtrue
 */
export const isChangingCall = (e: ToolCallInput): boolean =>
  e.agentId === undefined && CHANGING_TOOLS.has(e.tool)

/**
 * ヒント行の末尾にブランチ名と未commitのファイル数を追加するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerGit = (on: On): void => {
  on('ui.render', { component: 'PromptHint' }, async ($, e, next) => {
    const info = await read($, git)
    if (info === null) {
      return next(e)
    }

    const tail = [
      e.props.tail,
      `⎇ ${info.branch}`,
      info.uncommitted > 0 ? `未commit ${info.uncommitted}` : undefined,
    ]
      .filter(part => part !== undefined && part !== '')
      .join(' · ')

    return next({ ...e, props: { ...e.props, tail } })
  })
}
