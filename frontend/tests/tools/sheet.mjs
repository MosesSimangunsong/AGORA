// Alat bantu: menyusun beberapa PNG menjadi satu lembar (lewat halaman Chromium, tanpa pustaka tambahan).
// node tests/tools/sheet.mjs out.png kolom "x,y,w,h" file1.png file2.png ...
import { readFileSync, writeFileSync } from 'node:fs'
import { chromium } from '@playwright/test'

const [out, cols, crop, ...files] = process.argv.slice(2)
const [cx, cy, cw, ch] = crop.split(',').map(Number)
const browser = await chromium.launch()
const page = await browser.newPage()
const data = files.map((f) => 'data:image/png;base64,' + readFileSync(f).toString('base64'))
const png = await page.evaluate(
  async ({ data, cols, cx, cy, cw, ch }) => {
    const rows = Math.ceil(data.length / cols)
    const c = document.createElement('canvas')
    c.width = cw * cols
    c.height = ch * rows
    const ctx = c.getContext('2d')
    for (let i = 0; i < data.length; i++) {
      const img = new Image()
      img.src = data[i]
      await img.decode()
      ctx.drawImage(img, cx, cy, cw, ch, (i % cols) * cw, Math.floor(i / cols) * ch, cw, ch)
    }
    return c.toDataURL('image/png').split(',')[1]
  },
  { data, cols: Number(cols), cx, cy, cw, ch },
)
writeFileSync(out, Buffer.from(png, 'base64'))
await browser.close()
