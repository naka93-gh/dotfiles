import { atom, read } from 'claude-code'
import type { Color } from 'claude-code'

import { PROGRESS_TOOL } from './flow'
import { countLines } from './format'
import type { On } from './on'
import { parseTestResult } from './test-result'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const testPatterns = atom(
  { plugin: 'layout', key: 'testPatterns' } as const,
  null,
  { shape: 'test-patterns-1' },
)

type ToolStyle = { icon: string; color?: Color; isDim?: boolean }

const EDIT_TOOLS = new Set(['Edit', 'Write', 'NotebookEdit'])
const READ_TOOLS = new Set(['Read', 'Grep', 'Glob', 'LS'])
const AGENT_TOOLS = new Set(['Agent', 'Task'])

/**
 * ツール名からアイコンと色を決定する
 *
 * @param tool - ツール名
 * @returns アイコンと色
 */
const styleOf = (tool: string): ToolStyle => {
  if (EDIT_TOOLS.has(tool)) {
    return { icon: '✎', color: 'warning' }
  }
  if (tool === 'Bash') {
    return { icon: '▶', color: 'error' }
  }
  if (READ_TOOLS.has(tool)) {
    return { icon: '◦', isDim: true }
  }
  if (AGENT_TOOLS.has(tool)) {
    return { icon: '◆', color: 'magenta' }
  }

  return { icon: '•', isDim: true }
}

/**
 * 編集系のツールの引数から、増えた行数と減った行数を集計する
 *
 * @param tool - ツール名
 * @param input - ツールの引数
 * @returns 増えた行数と減った行数
 *   編集系のツールでないときはnull
 */
const lineDelta = (
  tool: string,
  input: unknown,
): { added: number; removed: number } | null => {
  if (typeof input !== 'object' || input === null) {
    return null
  }

  const args = input as Record<string, unknown>
  if (tool === 'Edit') {
    return {
      added: countLines(args.new_string),
      removed: countLines(args.old_string),
    }
  }
  if (tool === 'Write') {
    return { added: countLines(args.content), removed: 0 }
  }

  return null
}

/**
 * ツールの行にアイコン・色・増減の行数・テスト結果のバッジを付与するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerTools = (on: On): void => {
  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    // 段階の報告は帯と区切り線に出るので、会話の中の行は出さない
    if (e.props.tool === PROGRESS_TOOL) {
      const { Box } = $.ui.resolve(e)

      return <Box />
    }

    const { Box, Text } = $.ui.resolve(e)
    const style = styleOf(e.props.tool)
    const delta = lineDelta(e.props.tool, e.props.input)
    const patterns = await read($, testPatterns)
    const result =
      e.props.tool === 'Bash' && !e.props.isRunning && patterns !== null
        ? parseTestResult(e.props.output, patterns)
        : null

    return (
      <Box flexDirection="column">
        <Box>
          <Text color={style.color} dimColor={style.isDim}>
            {style.icon}{' '}
          </Text>
          <Box flexGrow={1} flexDirection="column">
            {await next(e)}
          </Box>
          {delta !== null && (
            <Text>
              {' '}
              <Text color="success">+{delta.added}</Text>{' '}
              <Text color="error">−{delta.removed}</Text>
            </Text>
          )}
        </Box>
        {result !== null && (
          <Box paddingLeft={2}>
            <Text color="success">✓ {result.passed} passed</Text>
            <Text dimColor>{'  '}</Text>
            <Text color={result.failed > 0 ? 'error' : undefined} dimColor={result.failed === 0}>
              ✗ {result.failed} failed
            </Text>
          </Box>
        )}
      </Box>
    )
  })

  on('ui.render', { component: 'ToolGroup' }, async ($, e, next) => {
    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box>
        <Text dimColor>◦ </Text>
        <Box flexGrow={1} flexDirection="column">
          {await next(e)}
        </Box>
      </Box>
    )
  })
}
