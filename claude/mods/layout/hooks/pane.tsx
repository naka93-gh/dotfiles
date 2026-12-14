import { atom, read } from 'claude-code'

import { DONE, PANE_ID, STAGES } from './flow'
import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const git = atom({ plugin: 'layout', key: 'git' } as const, null, {
  shape: 'git-1',
})
const progress = atom({ plugin: 'layout', key: 'progress' } as const, null, {
  shape: 'progress-3',
})

const SHOWN_FILES = 10

/**
 * 段階・レビューの指摘・変更したファイルを表示するパネルを描画するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerPane = (on: On): void => {
  on(
    'ui.render',
    { component: 'Pane', requestId: PANE_ID },
    async ($, e) => {
      const { Box, Text } = $.ui.resolve(e)
      const current = await read($, progress)
      const info = await read($, git)

      if (current === null) {
        return (
          <Box>
            <Text dimColor>/taskか/agent-flowを始めると、ここに進行が出る</Text>
          </Box>
        )
      }

      const stages = STAGES[current.flow]
      const currentIndex =
        current.stage === DONE ? stages.length : stages.indexOf(current.stage)
      const changes = info?.changes ?? []

      return (
        <Box flexDirection="column" gap={1}>
          <Box flexDirection="column">
            <Text dimColor>段階（{current.flow}）</Text>
            {stages.map((stage, i) => (
              <Text
                color={
                  i < currentIndex
                    ? 'success'
                    : i === currentIndex
                      ? 'cyan'
                      : undefined
                }
                dimColor={i > currentIndex}
                weight={i === currentIndex ? 'bold' : undefined}
              >
                {i < currentIndex ? '✓' : i === currentIndex ? '●' : '○'}{' '}
                {stage}
                {i === currentIndex && current.detail !== undefined
                  ? ` ${current.detail}`
                  : ''}
              </Text>
            ))}
          </Box>
          {current.review !== undefined && (
            <Box flexDirection="column">
              <Text dimColor>レビューの指摘</Text>
              <Text>
                <Text color="error">高 {current.review.high}</Text>
                <Text dimColor>{'  '}</Text>
                <Text color="warning">中 {current.review.mid}</Text>
                <Text dimColor>
                  {'  '}低 {current.review.low}
                </Text>
              </Text>
            </Box>
          )}
          <Box flexDirection="column">
            <Text dimColor>変更したファイル</Text>
            {changes.length === 0 && <Text dimColor>なし</Text>}
            {changes.slice(0, SHOWN_FILES).map(change => (
              <Text>
                {change.path} <Text color="success">+{change.added}</Text>{' '}
                <Text color="error">−{change.removed}</Text>
              </Text>
            ))}
            {changes.length > SHOWN_FILES && (
              <Text dimColor>ほか{changes.length - SHOWN_FILES}件</Text>
            )}
          </Box>
        </Box>
      )
    },
  )
}
