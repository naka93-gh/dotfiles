import { describe, expect, test } from 'claude-code/testing'

import { lineDelta } from './tools'

describe('lineDelta', () => {
  test('Editの差分があるとき差分の+行と-行の数を返却する', () => {
    const output = {
      structuredPatch: [
        { lines: [' a', '-b', '+b2', '+b3', ' c'] },
        { lines: ['-d'] },
      ],
    }

    expect(lineDelta('Edit', output)).toEqual({ added: 2, removed: 2 })
  })

  test('Writeでファイルを上書きしたとき差分の+行と-行の数を返却する', () => {
    const output = {
      type: 'update',
      content: 'a\nb\n',
      structuredPatch: [{ lines: ['-a', '+a', '+b'] }],
    }

    expect(lineDelta('Write', output)).toEqual({ added: 2, removed: 1 })
  })

  test('Writeでファイルを新しく作ったとき内容の行数を返却する', () => {
    const output = { type: 'create', content: 'a\nb\n', structuredPatch: [] }

    expect(lineDelta('Write', output)).toEqual({ added: 2, removed: 0 })
  })

  test('structuredPatch欠落のとき0件を返却する', () => {
    expect(lineDelta('Edit', {})).toEqual({ added: 0, removed: 0 })
  })

  test('結果が出る前のときnullを返却する', () => {
    expect(lineDelta('Edit', undefined)).toBeNull()
  })

  test('編集系でないツールのときnullを返却する', () => {
    expect(lineDelta('Bash', { structuredPatch: [] })).toBeNull()
  })
})
