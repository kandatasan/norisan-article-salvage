<?php
if (!defined('ABSPATH') || !post_type_exists('blog_parts') || !shortcode_exists('blog_parts')) throw new RuntimeException('SWELL unavailable');
if (wp_parse_url(home_url(), PHP_URL_HOST) !== 'tsurikue.com') throw new RuntimeException('Wrong site');
$hashes=['2858f178429ff511ec48e0fed36cdcb39d2366b998a7c0a8847915afef0ae5c9','4637515e97b039ab181da94dbc3bc6a4704c51c82dea53afc7163376da85240e'];
$ids=get_posts(['post_type'=>'attachment','post_status'=>'inherit','post_mime_type'=>'image','posts_per_page'=>150,'orderby'=>'ID','order'=>'DESC','fields'=>'ids']);
$matches=[];
foreach($ids as $id){
  foreach(array_unique(array_filter([get_attached_file($id),wp_get_original_image_path($id)])) as $path){
    if(is_file($path) && is_readable($path) && in_array(hash_file('sha256',$path),$hashes,true)) $matches[(int)$id]=true;
  }
}
if(count($matches)!==1) throw new RuntimeException('Expected exactly one uploaded matching banner; found '.count($matches));
$media=(int)array_key_first($matches);
$img=wp_get_attachment_image_src($media,'full');
if(!$img || (int)$img[1]!==1536 || (int)$img[2]!==864 || wp_parse_url($img[0],PHP_URL_HOST)!=='tsurikue.com') throw new RuntimeException('Unexpected image properties');
$title='晒した代償｜小説バナー';
$slug='sarashita-daisho-novel-banner';
$url='https://kakuyomu.jp/works/11054822668470419079';
$copy='伏線にとことんこだわって書きました！<br>面白かったら、★で応援してもらえると嬉しいです。';
$attrs=wp_json_encode(['id'=>$media,'sizeSlug'=>'full','linkDestination'=>'custom'],JSON_UNESCAPED_SLASHES);
$content='<!-- wp:image '.$attrs.' -->'."\n".'<figure class="wp-block-image size-full"><a href="'.esc_url($url).'" target="_blank" rel="noopener noreferrer"><img src="'.esc_url($img[0]).'" alt="管理人の小説『晒した代償』をカクヨムで無料で読む" class="wp-image-'.$media.'"/></a></figure>'."\n".'<!-- /wp:image -->'."\n\n".'<!-- wp:paragraph {"align":"center","fontSize":"small"} -->'."\n".'<p class="has-text-align-center has-small-font-size">'.$copy.'</p>'."\n".'<!-- /wp:paragraph -->';
$found=[];
foreach(get_posts(['post_type'=>'blog_parts','post_status'=>['publish','draft','pending','private','future','trash'],'posts_per_page'=>-1]) as $p){
 if($p->post_name===$slug || $p->post_title===$title || strpos($p->post_content,$url)!==false) $found[]=$p;
}
if(count($found)>1) throw new RuntimeException('Duplicate blog parts');
$created=false;
if($found){
 $p=$found[0]; $id=$p->ID;
 if($p->post_title!==$title || $p->post_name!==$slug || $p->post_content!==$content || $p->post_status!=='publish') throw new RuntimeException('Existing blog part differs; refusing overwrite');
}else{
 $admins=get_users(['role'=>'administrator','fields'=>'ID','number'=>1,'orderby'=>'ID','order'=>'ASC']);
 if(count($admins)!==1) throw new RuntimeException('Admin author unavailable');
 $id=wp_insert_post(wp_slash(['post_type'=>'blog_parts','post_status'=>'draft','post_title'=>$title,'post_name'=>$slug,'post_content'=>$content,'post_author'=>(int)$admins[0],'comment_status'=>'closed','ping_status'=>'closed']),true);
 if(is_wp_error($id) || !$id) throw new RuntimeException('Insert failed');
 $created=true;
}
try {
 $p=get_post($id);
 if(!$p || $p->post_type!=='blog_parts' || $p->post_name!==$slug || $p->post_title!==$title || $p->post_content!==$content) throw new RuntimeException('Saved content mismatch');
 $render=do_blocks($p->post_content);
 if(substr_count($render,$url)!==1 || strpos($render,'wp-image-'.$media)===false || strpos($render,'伏線にとことんこだわって書きました！')===false) throw new RuntimeException('Render failed');
 if($created){
  $res=wp_update_post(['ID'=>$id,'post_status'=>'publish'],true);
  if(is_wp_error($res) || !$res) throw new RuntimeException('Publish failed');
 }
 $p=get_post($id);
 $shortcode='[blog_parts id="'.$id.'"]';
 $output=do_shortcode($shortcode);
 if(!$p || $p->post_status!=='publish' || $p->post_content!==$content || substr_count($output,$url)!==1 || strpos($output,'wp-image-'.$media)===false || strpos($output,'★で応援')===false) throw new RuntimeException('Published shortcode audit failed');
 echo "NOVEL_BANNER_RESULT=PASS\nNOVEL_BANNER_ID=$id\nNOVEL_BANNER_MEDIA=$media\nNOVEL_BANNER_IMAGE=".$img[0]."\nNOVEL_BANNER_STATUS=publish\nNOVEL_BANNER_SHORTCODE=$shortcode\n";
}catch(Throwable $e){
 if($created) wp_delete_post($id,true);
 throw $e;
}
