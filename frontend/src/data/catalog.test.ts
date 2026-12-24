import { expect, test } from 'vitest'
import { toCatalog } from './catalog'
import { film } from './testing'

test('keeps the order, splits off the films and finds titles by id', () => {
  const items = [film('tt2', { kind: 'series' }), film('tt3'), film('tt1')]
  const catalog = toCatalog({ items, usesTmdb: true })

  expect(catalog.titles).toEqual(items)
  expect(catalog.films.map((f) => f.id)).toEqual(['tt3', 'tt1'])
  expect(catalog.byId.get('tt2')).toBe(items[0])
  expect(catalog.byId.get('tt9')).toBeUndefined()
})
