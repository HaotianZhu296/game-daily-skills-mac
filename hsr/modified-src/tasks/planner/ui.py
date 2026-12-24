import time
from module.base.decorator import cached_property
from module.logger import logger
from module.ui.switch import Switch
from tasks.base.assets.assets_base_page import MENU_SCROLL, CLOSE
from tasks.base.page import page_planner, page_menu, page_guide
from tasks.base.assets.assets_base_page import GUIDE_CLOSE
from tasks.base.ui import UI
from tasks.character.keywords import combat_type, character_path
from tasks.planner.assets import assets_planner_selectpath as assets_path, assets_planner_selecttype as assets_type
from tasks.planner.assets.assets_planner_enter import *
from tasks.planner.assets.assets_planner_result import RECALCULATE
from tasks.planner.assets.assets_planner_select import *
from tasks.planner.assets.assets_planner_tutorial import *


class SwitchTarget(Switch):
    def handle_additional(self, main):
        if main.appear_then_click(RECALCULATE, interval=3):
            return True
        return False


# 2026-12-21: the planner character drawer now shows the path filters as a left column of
# 10 icons (new Elation path added), smaller and shifted. The selected path is drawn as a
# white filled circle, so detect the selected slot by brightness instead of templates.
PLANNER_PATH_SLOTS = [
    (127, 'All_CHECK'),
    (184, 'Destruction'),
    (241, 'The_Hunt'),
    (298, 'Erudition'),
    (356, 'Harmony'),
    (413, 'Nihility'),
    (470, 'Preservation'),
    (527, 'Abundance'),
    (585, 'Remembrance'),
    (641, 'Elation'),
]


def planner_path_selected_slot(image):
    """
    Returns:
        int | None: index into PLANNER_PATH_SLOTS of the highlighted (white circle) path icon.
    """
    import numpy as np
    if image is None:
        return None
    best, best_frac = None, 0.0
    for i, (cy, _) in enumerate(PLANNER_PATH_SLOTS):
        patch = image[cy - 20:cy + 20, 32:75]
        if patch.size == 0:
            continue
        frac = float((np.asarray(patch).min(axis=2) > 200).mean())
        if frac > best_frac:
            best, best_frac = i, frac
    if best is None or best_frac < 0.25:
        return None
    return best


class SwitchPath(Switch):
    def get(self, main):
        """
        Args:
            main (ModuleBase):

        Returns:
            str: state name or 'unknown'.
        """
        if getattr(self, 'name', '') == 'CharacterPath':
            slot = planner_path_selected_slot(main.device.image)
            if slot is not None:
                name = PLANNER_PATH_SLOTS[slot][1]
                for data in self.state_list:
                    st = data['state']
                    st_name = getattr(st, 'name', st)
                    if str(st_name) == name:
                        return st
                return 'unknown'
        for data in self.state_list:
            if main.match_template_color(data['check_button']):
                return data['state']

        return 'unknown'


class SwitchType(SwitchPath):
    def add_state(self, state, check_button, click_button=None):
        # Load search
        if check_button is not None:
            check_button.load_search(assets_type.TYPE_SEARCH.area)
        if click_button is not None:
            click_button.load_search(assets_type.TYPE_SEARCH.area)
        return super().add_state(state, check_button, click_button)


class PlannerUI(UI):
    def handle_planner_aside_close(self, interval=3):
        """
        Returns:
            bool: If clicked
        """
        if self.match_template_luma(ASIDE_CLOSE, interval=interval):
            self.device.click(ASIDE_CLOSE)
            return True
        return False

    def ui_ensure_planner(self):
        """
        Pages:
            in: any
            out: page_planner, MATERIAL_CALCULATION_CHECK
        """
        logger.info('UI ensure planner')
        page = self.ui_get_current_page()
        if page is page_planner:
            pass
        else:
            self.ui_goto(page_menu)

        menu_swiped_at = 0
        planner_clicked_at = 0
        for _ in self.loop():
            if self.is_in_planner_material():
                logger.info('is_in_planner_material')
                break

            # 2026-12-21: a click on MENU_GOTO_PLANNER right after the menu swipe can land on
            # the neighbouring entry while the menu is still scrolling, opening the
            # 攻略指南 page, where nothing below matches and the loop gets stuck.
            if self.ui_page_appear(page_guide) or self._planner_on_guide_page():
                logger.warning('Landed on page_guide (攻略指南) instead of planner, closing it')
                # GUIDE_CLOSE template does not match the current 攻略指南 close button; use its fixed spot
                from module.base.button import Button
                self.device.click(Button(area=(1196, 34, 1224, 62), color=(73, 73, 73),
                                         button=(1196, 34, 1224, 62), name='GUIDE_CLOSE_FIXED'))
                self.interval_reset(page_menu)
                continue

            # 2026-12-21: after clicking the menu entry the game shows a dimmed loading overlay on the
            # menu for a while; MENU_GOTO_PLANNER still matches through it, and clicking again during
            # loading makes the load fail and drops back to page_main. Wait instead of re-clicking.
            if planner_clicked_at and time.time() - planner_clicked_at < 15:
                if self.match_template_luma(MENU_GOTO_PLANNER) and not self.is_in_planner_material():
                    continue

            # 2026-12-21: if the planner failed to open and the game fell back to page_main, go to menu again
            if self.is_in_main():
                logger.info("At page_main while ensuring planner, goto page_menu")
                planner_clicked_at = 0
                self.ui_goto(page_menu)
                continue

            # switch to nav MATERIAL_CALCULATION_CHECK
            if self.match_template_luma(MATERIAL_CALCULATION_CLICK, interval=3):
                self.device.click(MATERIAL_CALCULATION_CLICK)
                continue
            # from page_menu to page_planner
            if self.match_template_luma(MENU_GOTO_PLANNER, interval=3):
                # 2026-12-21: after swiping the menu, wait until the menu stopped scrolling
                # before trusting the matched position.
                if menu_swiped_at and time.time() - menu_swiped_at < 4:
                    if not self._planner_menu_stable():
                        continue
                    menu_swiped_at = 0
                    # raw match: the interval timer was just reset by the check above
                    if not MENU_GOTO_PLANNER.match_template_luma(self.device.image):
                        continue
                self.device.click(MENU_GOTO_PLANNER)
                planner_clicked_at = time.time()
                self.interval_reset(page_menu.check_button)
                continue
            # from result page to calculate
            if self.appear_then_click(RECALCULATE, interval=3):
                continue
            # swipe down page_menu, no swipe if MENU_GOTO_PLANNER is already insight
            if self.ui_page_appear(page_menu, interval=3):
                if not self.match_template_luma(MENU_GOTO_PLANNER):
                    # swipe directly, as player might have random menu skin
                    self.device.swipe_vector(
                        vector=(0, 200), box=MENU_SCROLL.area, random_range=(0, -20, 0, 20), padding=0)
                    self.interval_reset(page_menu, interval=3)
                    menu_swiped_at = time.time()
                    continue
            # skip tons of tutorials
            for button in [
                TUTOTIAL_CHARACTER,
                TUTOTIAL_CHARACTER_LINEUP,
                TUTOTIAL_AUTO_MATCH,
                TUTOTIAL_CHANGE_CONFIGURATION,
                TUTOTIAL_RECOMMEND_LINEUP,
                TUTOTIAL_RECOMMEND_LINEUP_AUTO_MATCH,
                # ASIDE_CLOSE,
            ]:
                if self.match_template_luma(button, interval=2):
                    self.device.click(button)
                    continue
            if self.handle_planner_aside_close():
                continue

    def _planner_on_guide_page(self):
        """
        The 攻略指南 page has a bright purple vertical strip along the left edge
        (around RGB 127,124,230); planner / menu pages are dark navy there.
        """
        import numpy as np
        img = self.device.image
        if img is None:
            return False
        strip = img[150:600, 6:36].astype(int)
        mean = strip.reshape(-1, 3).mean(axis=0)
        return bool(mean[2] > 150 and mean[2] - mean[1] > 50 and mean[0] > 80)

    def _planner_menu_stable(self, timeout=3.0):
        """Wait until two consecutive screenshots of the menu are (almost) identical."""
        import numpy as np
        deadline = time.time() + timeout
        prev = self.device.image
        while time.time() < deadline:
            self.device.sleep(0.4)
            self.device.screenshot()
            cur = self.device.image
            diff = float(np.mean(np.abs(
                cur[240:690, 750:1170].astype(float) - prev[240:690, 750:1170].astype(float))))
            prev = cur
            if diff < 1.0:
                return True
        logger.warning('Planner menu did not stabilize in time')
        return True

    def planner_exit(self):
        """
        Pages:
            in: page_planner
            out: page_menu
        """
        logger.info('Planner exit')
        CLOSE.clear_offset()
        for _ in self.loop():
            if self.ui_page_appear(page_menu):
                logger.info('At page_menu')
                break
            if self.is_in_main():
                logger.info('At is_in_main')
                break
            if self.handle_ui_close(page_planner.check_button):
                continue
            if self.handle_planner_aside_close():
                continue

    @cached_property
    def planner_calculate_target(self):
        switch = SwitchTarget('CalculateTarget', is_selector=True)
        switch.add_state(CHARACTER_MATERIAL_CHECK,
                         check_button=CHARACTER_MATERIAL_CHECK, click_button=CHARACTER_MATERIAL_CLICK)
        switch.add_state(CONE_MATERIAL_CHECK,
                         check_button=CONE_MATERIAL_CHECK, click_button=CONE_MATERIAL_CLICK)
        return switch

    @cached_property
    def planner_character_path(self):
        switch = SwitchPath('CharacterPath', is_selector=True)
        switch.add_state(assets_path.All_CHECK, check_button=assets_path.All_CHECK)
        switch.add_state(character_path.Destruction, check_button=assets_path.Destruction_CHECK)
        switch.add_state(character_path.The_Hunt, check_button=assets_path.The_Hunt_CHECK)
        switch.add_state(character_path.Erudition, check_button=assets_path.Erudition_CHECK)
        switch.add_state(character_path.Harmony, check_button=assets_path.Harmony_CHECK)
        switch.add_state(character_path.Nihility, check_button=assets_path.Nihility_CHECK)
        switch.add_state(character_path.Preservation, check_button=assets_path.Preservation_CHECK)
        switch.add_state(character_path.Abundance, check_button=assets_path.Abundance_CHECK)
        switch.add_state(character_path.Remembrance, check_button=assets_path.Remembrance_CHECK)
        return switch

    @cached_property
    def planner_character_type(self):
        switch = SwitchType('CharacterType', is_selector=True)
        switch.add_state(assets_type.All_CHECK,
                         check_button=assets_type.All_CHECK, click_button=assets_type.All_CLICK)
        switch.add_state(combat_type.Physical,
                         check_button=assets_type.Physical_CHECK, click_button=assets_type.Physical_CLICK)
        switch.add_state(combat_type.Fire,
                         check_button=assets_type.Fire_CHECK, click_button=assets_type.Fire_CLICK)
        switch.add_state(combat_type.Ice,
                         check_button=assets_type.Ice_CHECK, click_button=assets_type.Ice_CLICK)
        switch.add_state(combat_type.Lightning,
                         check_button=assets_type.Lightning_CHECK, click_button=assets_type.Lightning_CLICK)
        switch.add_state(combat_type.Wind,
                         check_button=assets_type.Wind_CHECK, click_button=assets_type.Wind_CLICK)
        switch.add_state(combat_type.Quantum,
                         check_button=assets_type.Quantum_CHECK, click_button=assets_type.Quantum_CLICK)
        switch.add_state(combat_type.Imaginary,
                         check_button=assets_type.Imaginary_CHECK, click_button=assets_type.Imaginary_CLICK)
        return switch

    def is_in_planner_material(self, interval=0):
        if self.match_template_color(MATERIAL_CALCULATION_CHECK, threshold=20, interval=interval):
            return True
        return False

    def is_in_planner_select(self, interval=0):
        if interval and not self.interval_is_reached(assets_path.All_CHECK, interval=interval):
            return False

        appear = False
        if planner_path_selected_slot(self.device.image) is not None:
            appear = True
        if not appear and assets_path.All_CHECK.match_template_luma(self.device.image):
            appear = True
        if not appear:
            if assets_path.All_CLICK.match_template_luma(self.device.image):
                appear = True

        if appear and interval:
            self.interval_reset(assets_path.All_CHECK, interval=interval)

        return appear

    def planner_character_enter(self):
        """
        Page:
            in: page_planner, MATERIAL_CALCULATION_CHECK, CHARACTER_MATERIAL_CHECK
            out: is_in_planner_select
        """
        logger.info('Planner character enter')
        for _ in self.loop():
            if self.is_in_planner_select():
                break
            # enter might take long
            if self.match_template_luma(SELECT_ENTER, interval=5):
                self.device.click(SELECT_ENTER)
                continue
            if self.match_template_luma(CHARACTER_SWITCH, interval=5):
                self.device.click(CHARACTER_SWITCH)
                continue

    def planner_cone_enter(self):
        """
        Page:
            in: page_planner, MATERIAL_CALCULATION_CHECK, CHARACTER_MATERIAL_CHECK
            out: is_in_planner_select
        """
        logger.info('Planner cone enter')
        for _ in self.loop():
            if self.is_in_planner_select():
                break
            # enter might take long
            if self.match_template_luma(CONE_EMPTY, interval=5):
                self.device.click(CONE_EMPTY)
                continue
            if self.match_template_luma(CONE_SWITCH, interval=5):
                self.device.click(CONE_SWITCH)
                continue

    def planner_aside_close(self):
        logger.info('Planner aside close')
        for _ in self.loop():
            if self.ui_page_appear(page_planner):
                logger.info(f'At {page_planner}')
                break
            if self.handle_planner_aside_close():
                continue

    def planner_insight_character(self):
        """
        Swipe up to insight character
        """
        logger.info('Planner insight character')
        for _ in self.loop():
            if self.match_template_luma(SELECT_ENTER):
                logger.info(f'Insight character at {SELECT_ENTER}')
                break
            if self.appear(CHARACTER_SWITCH):
                logger.info(f'Insight character at {CHARACTER_SWITCH}')
                break

            if self.handle_planner_aside_close():
                continue
            if self.is_in_planner_material(interval=3):
                self.device.swipe_vector(
                    (0, 200), box=SELECT_LIST_SWIPE_AREA.area, name='INSIGHT_CHARACTER_SWIPE')
                continue

    def planner_insight_cone(self):
        """
        Swipe up to insight cone
        """
        logger.info('Planner insight cone')
        for _ in self.loop():
            if self.match_template_luma(SELECT_ENTER):
                logger.info(f'Insight cone at {SELECT_ENTER}')
                break
            if self.match_template_luma(CONE_EMPTY):
                logger.info(f'Insight cone at {CONE_EMPTY}')
                break
            if self.appear(CONE_LEVEL):
                # wait until swipe end and CONE_LEVEL at its position
                if CONE_LEVEL.matched_button._button_offset[1] <= 7:
                    logger.info(f'Insight cone at {CONE_LEVEL}')
                    break

            if self.handle_planner_aside_close():
                continue
            if self.is_in_planner_material(interval=3):
                self.device.swipe_vector(
                    (0, -200), box=SELECT_LIST_SWIPE_AREA.area, name='INSIGHT_CHARACTER_SWIPE')
                continue
