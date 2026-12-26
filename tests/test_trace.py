# SPDX-License-Identifier: GPL-3.0-only
"""Sanitized Wayland protocol fixtures with deliberately small synthetic object IDs."""

import unittest

from hdr_lab.players import Evidence

MESSAGES = [
    "-> wp_color_manager_v1#1.get_surface(new id wp_color_management_surface_v1#2, wl_surface#3)",
    "-> wp_image_description_creator_params_v1#4.set_primaries_named(6)",
    "-> wp_image_description_creator_params_v1#4.set_tf_named(11)",
    "-> wp_image_description_creator_params_v1#4.create(new id wp_image_description_v1#5)",
    "wp_image_description_v1#5.ready2(0, 7)",
    "-> wp_color_management_surface_v1#2.set_image_description(wp_image_description_v1#5, 0)",
    "-> wp_image_description_v1#5.destroy()",
    "-> wl_surface#3.commit()",
]
P010 = [
    "VO: [dmabuf-wayland] 1920x1080 vaapi[p010]",
    "-> wp_color_representation_manager_v1#7.get_surface(new id wp_color_representation_surface_v1#6, wl_surface#3)",
    "-> wp_color_representation_surface_v1#6.set_coefficients_and_range(6, 2)",
]
VK = [
    "Picked surface configuration 2: VK_FORMAT_A2B10G10R10_UNORM_PACK32 + VK_COLOR_SPACE_HDR10_ST2084_EXT"
]


def parse(messages: list[str]) -> Evidence:
    """Play one artificial trace without a running compositor."""
    trace = Evidence()
    for msg in messages:
        trace.feed(msg)
    return trace


class Trace(unittest.TestCase):
    def test_named_pq_and_transport(self) -> None:
        self.assertTrue(parse(P010 + MESSAGES).confirmed("direct"))
        self.assertFalse(parse(MESSAGES + VK).confirmed("direct"))
        self.assertFalse(parse(P010[:1] + MESSAGES).confirmed("direct"))
        self.assertTrue(
            parse([line.replace("ready2(0, 7)", "ready(1)") for line in MESSAGES] + VK).confirmed("mpv")
        )
        self.assertTrue(parse([line.replace("#", "@") for line in MESSAGES] + VK).confirmed("vlc"))

    def test_advertised_support_alone_does_not_pass(self) -> None:
        self.assertFalse(parse(["wp_color_manager_v1#1.supported_tf_named(11)"] + VK).confirmed("mpv"))
        for index in (0, 1, 2, 3, 4, 5, 7):
            self.assertFalse(parse(MESSAGES[:index] + MESSAGES[index + 1 :] + VK).confirmed("mpv"), index)

    def test_object_identity_and_order(self) -> None:
        for index, old in [(2, "#4"), (4, "#5"), (5, "#2"), (5, "#5"), (7, "#3")]:
            altered = MESSAGES.copy()
            altered[index] = altered[index].replace(old, "#9")
            self.assertFalse(parse(P010 + altered).confirmed("direct"), index)
        self.assertFalse(parse(list(reversed(MESSAGES)) + P010).committed)

    def test_different_surfaces_do_not_combine(self) -> None:
        wrong = [item.replace("wl_surface#3", "wl_surface#8") for item in P010]
        self.assertFalse(parse(wrong + MESSAGES).confirmed("direct"))
        self.assertFalse(parse(MESSAGES + P010).confirmed("direct"))

    def test_unset_before_commit(self) -> None:
        lines = MESSAGES[:-1] + [
            "-> wp_color_management_surface_v1#2.unset_image_description()",
            MESSAGES[-1],
        ]
        self.assertFalse(parse(lines + VK).confirmed("mpv"))
