import type { Register } from 'claude-code'

/**
 * 投稿のカード表示と入力欄上の状態の帯を登録する
 *
 * @param on - フックを登録する関数
 */
export const register: Register = on => {
  on(
    'ui.render',
    { component: 'UserMessage', props: { origin: { kind: 'composer' } } },
    ($, e) => {
      const { Box, Text } = $.ui.resolve(e)

      // 標準の行は上マージンと❯を含むため、next(e)で包まず本文だけを描画する
      return (
        <Box borderStyle="round" paddingX={1}>
          <Text>{e.props.text}</Text>
        </Box>
      )
    },
  )

  on('ui.render', { component: 'AbovePrompt' }, ($, e, next) => {
    if (e.props.hasSurvey) {
      return next(e)
    }

    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box borderStyle="round" borderColor="cyan" paddingX={1}>
        <Text>{e.props.isWorking ? '作業中…' : '待機中'}</Text>
      </Box>
    )
  })
}
