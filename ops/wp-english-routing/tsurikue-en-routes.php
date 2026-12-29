<?php
/**
 * Plugin Name: Tsurikue English pilot routes
 * Description: Narrow bilingual routing for twenty-eight approved travel article pairs.
 * Version: 0.10.0
 *
 * MU plugin: do not translate, edit or republish Japanese content.
 * The routes only become public when the corresponding English posts are published.
 */
if (!defined('ABSPATH')) { exit; }

/**
 * Explicit, auditable translations. Keep Japanese slug and content unchanged.
 * All post IDs and source slugs are verified by project audits.
 */
function tsurikue_en_pairs() {
    return array(
        array('ja_id' => 2647, 'en_id' => 4375, 'en_path' => 'orizuru-tower', 'en_slug' => 'orizuru-tower-english'),
        array('ja_id' => 2664, 'en_id' => 4380, 'en_path' => 'yamaguchi-road-trip', 'en_slug' => 'yamaguchi-roadtrip-english'),
        array('ja_id' => 3730, 'en_id' => 4392, 'en_path' => 'okunoshima-rabbit-island', 'en_slug' => 'okunoshima-rabbit-island-english'),
        array('ja_id' => 3438, 'en_id' => 4391, 'en_path' => 'matsue-vogel-park', 'en_slug' => 'matsue-vogel-park-english'),
        array('ja_id' => 2658, 'en_id' => 4393, 'en_path' => 'tottori-road-trip', 'en_slug' => 'tottori-drive-english'),
        array('ja_id' => 3384, 'en_id' => 4402, 'en_path' => 'kochi-road-trip', 'en_slug' => 'kochi-roadtrip-english'),
        array('ja_id' => 3882, 'en_id' => 4403, 'en_path' => 'kurahashi-island', 'en_slug' => 'kurahashi-island-english'),
        array('ja_id' => 2408, 'en_id' => 4409, 'en_path' => 'mikawa-mu-valley', 'en_slug' => 'mikawa-mu-valley-english'),
        array('ja_id' => 2125, 'en_id' => 4410, 'en_path' => 'nagase-beach', 'en_slug' => 'nagase-beach-etajima-english'),
        array('ja_id' => 1887, 'en_id' => 4408, 'en_path' => 'etajima-island', 'en_slug' => 'etajima-island-guide-english'),
        array('ja_id' => 1955, 'en_id' => 4417, 'en_path' => 'sera-day-trip', 'en_slug' => 'sera-day-trip-english'),
        array('ja_id' => 1996, 'en_id' => 4418, 'en_path' => 'sera-kogen-farm', 'en_slug' => 'sera-kogen-farm-english'),
        array('ja_id' => 2479, 'en_id' => 4427, 'en_path' => 'tsunoshima-bridge', 'en_slug' => 'tsunoshima-bridge-english'),
        array('ja_id' => 2437, 'en_id' => 4425, 'en_path' => 'motonosumi-shrine', 'en_slug' => 'motonosumi-shrine-english'),
        array('ja_id' => 2941, 'en_id' => 4426, 'en_path' => 'saijo-sake-street', 'en_slug' => 'saijo-sake-street-english'),
        array('ja_id' => 3507, 'en_id' => 4424, 'en_path' => 'kurashiki-bikan-quarter', 'en_slug' => 'kurashiki-bikan-quarter-english'),
        array('ja_id' => 3633, 'en_id' => 4432, 'en_path' => 'karato-market', 'en_slug' => 'karato-market-english'),
        array('ja_id' => 4138, 'en_id' => 4433, 'en_path' => 'sakaiminato-mizuki-road', 'en_slug' => 'sakaiminato-mizuki-road-english'),
        array('ja_id' => 3483, 'en_id' => 4434, 'en_path' => 'tamatsukuri-onsen-footbath', 'en_slug' => 'tamatsukuri-onsen-footbath-english'),
        array('ja_id' => 4045, 'en_id' => 5125, 'en_path' => 'sakaiminato-seafood-market', 'en_slug' => 'sakaiminato-seafood-market-english'),
        array('ja_id' => 3521, 'en_id' => 5123, 'en_path' => 'beppu-benten-pond', 'en_slug' => 'beppu-benten-pond-english'),
        array('ja_id' => 2635, 'en_id' => 5124, 'en_path' => 'hiroshima-to-beppu-road-trip', 'en_slug' => 'hiroshima-to-beppu-road-trip-english'),
        array('ja_id' => 2927, 'en_id' => 5129, 'en_path' => 'dragon-quest-island', 'en_slug' => 'dragon-quest-island-english'),
        array('ja_id' => 2456, 'en_id' => 5131, 'en_path' => 'kulabo-taishokan', 'en_slug' => 'kulabo-taishokan-english'),
        array('ja_id' => 2657, 'en_id' => 5130, 'en_path' => 'hamamura-onsen-totoya', 'en_slug' => 'hamamura-onsen-totoya-english'),
        array('ja_id' => 2011, 'en_id' => 5137, 'en_path' => 'yuki-day-trip', 'en_slug' => 'yuki-day-trip-english'),
        array('ja_id' => 1911, 'en_id' => 5135, 'en_path' => 'hiroshima-farm-gelato', 'en_slug' => 'hiroshima-farm-gelato-english'),
        array('ja_id' => 4162, 'en_id' => 5136, 'en_path' => 'sakaiminato-day-trip', 'en_slug' => 'sakaiminato-day-trip-english'),
    );
}

function tsurikue_en_pair_for_post($post_id) {
    foreach (tsurikue_en_pairs() as $pair) {
        if ((int) $post_id === $pair['ja_id'] || (int) $post_id === $pair['en_id']) {
            return $pair;
        }
    }
    return null;
}

function tsurikue_en_url_for_pair($pair) {
    return set_url_scheme(home_url('/en/' . $pair['en_path'] . '/'), 'https');
}

function tsurikue_en_add_rewrites() {
    foreach (tsurikue_en_pairs() as $pair) {
        add_rewrite_rule(
            '^en/' . preg_quote($pair['en_path'], '/') . '/?$',
            'index.php?post_type=post&name=' . $pair['en_slug'],
            'top'
        );
    }
}
add_action('init', 'tsurikue_en_add_rewrites', 20);

/** Let core canonical tags and the WordPress sitemap use the English URL. */
function tsurikue_en_post_link($permalink, $post, $leavename = false) {
    if (!($post instanceof WP_Post)) { return $permalink; }
    $pair = tsurikue_en_pair_for_post($post->ID);
    if (!$pair || (int) $post->ID !== $pair['en_id']) { return $permalink; }
    return tsurikue_en_url_for_pair($pair);
}
add_filter('post_link', 'tsurikue_en_post_link', 20, 3);

/** Keep legitimate /en/ requests from being canonical-redirected to native slugs. */
function tsurikue_en_redirect_canonical($redirect, $requested) {
    $path = wp_parse_url($requested, PHP_URL_PATH);
    if (!is_string($path)) { return $redirect; }
    foreach (tsurikue_en_pairs() as $pair) {
        if (rtrim($path, '/') === '/en/' . $pair['en_path']) {
            return false;
        }
    }
    return $redirect;
}
add_filter('redirect_canonical', 'tsurikue_en_redirect_canonical', 20, 2);

/** One canonical English URL only: redirect old native English slug on published posts. */
function tsurikue_en_redirect_native_slug() {
    if (!is_singular('post')) { return; }
    $post = get_queried_object();
    if (!($post instanceof WP_Post) || $post->post_status !== 'publish') { return; }
    $pair = tsurikue_en_pair_for_post($post->ID);
    if (!$pair || (int) $post->ID !== $pair['en_id']) { return; }
    $path = wp_parse_url(isset($_SERVER['REQUEST_URI']) ? $_SERVER['REQUEST_URI'] : '', PHP_URL_PATH);
    if (is_string($path) && rtrim($path, '/') === '/' . $pair['en_slug']) {
        wp_safe_redirect(tsurikue_en_url_for_pair($pair), 301);
        exit;
    }
}
add_action('template_redirect', 'tsurikue_en_redirect_native_slug', 1);

function tsurikue_en_pair_is_live($pair) {
    $ja = get_post($pair['ja_id']);
    $en = get_post($pair['en_id']);
    return $ja instanceof WP_Post && $en instanceof WP_Post
        && $ja->post_status === 'publish' && $en->post_status === 'publish';
}

function tsurikue_en_current_live_pair() {
    if (!is_singular('post')) { return null; }
    $pair = tsurikue_en_pair_for_post(get_queried_object_id());
    return $pair && tsurikue_en_pair_is_live($pair) ? $pair : null;
}

/** Google reciprocal language alternatives: only once both pages are public. */
function tsurikue_en_hreflang_head() {
    $pair = tsurikue_en_current_live_pair();
    if (!$pair) { return; }
    $ja_url = set_url_scheme(get_permalink($pair['ja_id']), 'https');
    $en_url = tsurikue_en_url_for_pair($pair);
    if (!$ja_url) { return; }
    echo "\n" . '<link rel="alternate" hreflang="ja" href="' . esc_url($ja_url) . '" />' . "\n";
    echo '<link rel="alternate" hreflang="en" href="' . esc_url($en_url) . '" />' . "\n";
}
add_action('wp_head', 'tsurikue_en_hreflang_head', 3);

/** Site language remains Japanese; the matched English article uses English lang. */
function tsurikue_en_language_attributes($attributes) {
    if (!is_singular('post')) { return $attributes; }
    $id = (int) get_queried_object_id();
    $pair = tsurikue_en_pair_for_post($id);
    if (!$pair || $id !== $pair['en_id']) { return $attributes; }
    if (preg_match('/\\blang=(["\\\']).*?\\1/', $attributes)) {
        return preg_replace('/\\blang=(["\\\']).*?\\1/', 'lang="en"', $attributes, 1);
    }
    return trim($attributes . ' lang="en"');
}
add_filter('language_attributes', 'tsurikue_en_language_attributes', 20);

/** Contextual language switch; does not change any stored Japanese post body. */
function tsurikue_en_content_language_switch($content) {
    if (!is_singular('post') || !in_the_loop() || !is_main_query()) { return $content; }
    $pair = tsurikue_en_current_live_pair();
    if (!$pair) { return $content; }
    $id = (int) get_queried_object_id();
    if ($id === $pair['ja_id']) {
        $label = 'Read this article in English';
        $target = tsurikue_en_url_for_pair($pair);
    } else {
        $label = '日本語で読む (Japanese version)';
        $target = set_url_scheme(get_permalink($pair['ja_id']), 'https');
    }
    $html = '<nav class="tsurikue-en-language-switch" aria-label="Article language">'
        . '<p><a href="' . esc_url($target) . '" hreflang="' . ($id === $pair['ja_id'] ? 'en' : 'ja') . '">'
        . esc_html($label) . '</a></p></nav>';
    return $html . $content;
}
add_filter('the_content', 'tsurikue_en_content_language_switch', 8);
