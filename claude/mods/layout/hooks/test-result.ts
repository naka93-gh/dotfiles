import { atom, update } from 'claude-code'
import type { EngineInterface } from 'claude-code'

import type { TestPatterns } from '../types'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const testPatterns = atom(
  { plugin: 'layout', key: 'testPatterns' } as const,
  null,
  { shape: 'test-patterns-1' },
)

const CONFIG_PATH = '.claude/layout.json'

export type TestResult = { passed: number; failed: number }

/**
 * 設定ファイルの内容から、テスト結果を解析する正規表現を抽出する
 *
 * @param text - `.claude/layout.json`の内容
 * @returns 正規表現の組
 *   設定が無い、または形が不正なときはnull
 */
const toPatterns = (text: string): TestPatterns | null => {
  try {
    const config: unknown = JSON.parse(text)
    const testResult =
      typeof config === 'object' && config !== null
        ? (config as Record<string, unknown>).testResult
        : undefined
    if (typeof testResult !== 'object' || testResult === null) {
      return null
    }

    const { passed, failed } = testResult as Record<string, unknown>
    if (typeof passed !== 'string' || typeof failed !== 'string') {
      return null
    }

    // 不正な正規表現をここで弾き、描画のたびに例外が出ないようにする
    new RegExp(passed)
    new RegExp(failed)

    return { passed, failed }
  } catch {
    return null
  }
}

/**
 * コマンドの出力から1つ目のキャプチャを数値として抽出する
 *
 * @param text - コマンドの出力
 * @param pattern - 件数を1つ目のキャプチャに持つ正規表現
 * @returns 件数
 *   一致しないときはnull
 */
const matchCount = (text: string, pattern: string): number | null => {
  const count = new RegExp(pattern).exec(text)?.[1]

  return count === undefined ? null : Number(count)
}

/**
 * Bashの出力からテストの成功数と失敗数を解析する
 *
 * @param output - Bashツールの出力
 * @param patterns - PJの設定にある正規表現
 * @returns 成功数と失敗数
 *   どちらも読み取れないときはnull
 */
export const parseTestResult = (
  output: unknown,
  patterns: TestPatterns,
): TestResult | null => {
  if (typeof output !== 'object' || output === null) {
    return null
  }

  const { stdout, stderr } = output as Record<string, unknown>
  const text = [stdout, stderr].filter(s => typeof s === 'string').join('\n')
  const passed = matchCount(text, patterns.passed)
  const failed = matchCount(text, patterns.failed)
  if (passed === null && failed === null) {
    return null
  }

  return { passed: passed ?? 0, failed: failed ?? 0 }
}

/**
 * PJの設定からテスト結果の正規表現を読み込む
 *
 * @param $ - エンジンのインターフェース
 */
export async function loadTestPatterns($: EngineInterface): Promise<void> {
  const text = await $.fs.read(CONFIG_PATH).catch(() => null)
  const patterns = typeof text === 'string' ? toPatterns(text) : null
  await update($, testPatterns, () => patterns)
}
