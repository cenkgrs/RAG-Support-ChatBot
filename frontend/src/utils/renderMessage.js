import DOMPurify from 'dompurify'
import { Marked } from 'marked'

const IMAGE_URL = /\.(webp|png|jpe?g)(\?.*)?$/i

const escapeHtml = (value) =>
  value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

const marked = new Marked({
  gfm: true,
  breaks: true,
  renderer: {
    // Dar pencerede başlıklar kalın metin olarak gösterilir
    heading({ tokens }) {
      return `<p><strong>${this.parser.parseInline(tokens)}</strong></p>`
    },
    hr() {
      return ''
    },
    link({ href, text, tokens }) {
      const url = escapeHtml(href)
      // Çıplak resim adresleri link değil resim olarak gösterilir
      if (text === href && IMAGE_URL.test(href)) return `<img src="${url}" alt="">`
      return `<a href="${url}">${this.parser.parseInline(tokens) || 'Ürün Linki'}</a>`
    },
  },
})

// Model çıktısı güvenilir değildir, sayfaya eklenmeden önce temizlenir
export const renderMessage = (markdown) => {
  const fragment = DOMPurify.sanitize(marked.parse(markdown), {
    RETURN_DOM_FRAGMENT: true,
    FORBID_TAGS: ['style', 'form'],
    FORBID_ATTR: ['style'],
  })
  fragment.querySelectorAll('a').forEach((link) => {
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
  })
  const holder = document.createElement('div')
  holder.append(fragment)
  return holder.innerHTML
}
