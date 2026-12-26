/* SPDX-License-Identifier: GPL-3.0-only */
#include <glib-object.h>
extern gboolean cogl_framebuffer_read_pixels(gpointer, int, int, int, int, int, guint8 *);
extern int cogl_framebuffer_get_width(gpointer);
extern int cogl_framebuffer_get_height(gpointer);
extern int cogl_pixel_format_get_bytes_per_pixel(int, int);
GBytes *readback_get(GObject *fb, int format)
{
  const int w = cogl_framebuffer_get_width(fb), h = cogl_framebuffer_get_height(fb);
  gsize size = (gsize) w * h * cogl_pixel_format_get_bytes_per_pixel(format, 0);
  guint8 *buf = g_malloc0(size);
  if (!cogl_framebuffer_read_pixels(fb, 0, 0, w, h, format, buf))
    g_error("Could not read the virtual output");
  return g_bytes_new_take(buf, size);
}
