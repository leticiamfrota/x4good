// Unique Constraints

// User
CREATE CONSTRAINT user_id_unique IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE;
CREATE CONSTRAINT user_username_unique IF NOT EXISTS FOR (u:User) REQUIRE u.username IS UNIQUE;

// Post
CREATE CONSTRAINT post_id_unique IF NOT EXISTS FOR (p:Post) REQUIRE p.post_id IS UNIQUE;

// Comment
CREATE CONSTRAINT comment_id_unique IF NOT EXISTS FOR (c:Comment) REQUIRE c.comment_id IS UNIQUE;

// Community
CREATE CONSTRAINT community_id_unique IF NOT EXISTS FOR (cm:Community) REQUIRE cm.community_id IS UNIQUE;

// Topic
CREATE CONSTRAINT topic_nome_unique IF NOT EXISTS FOR (t:Topic) REQUIRE t.nome IS UNIQUE;

// Hashtag
CREATE CONSTRAINT hashtag_tag_unique IF NOT EXISTS FOR (h:Hashtag) REQUIRE h.tag IS UNIQUE;

// Event
CREATE CONSTRAINT event_id_unique IF NOT EXISTS FOR (e:Event) REQUIRE e.event_id IS UNIQUE;

// Device
CREATE CONSTRAINT device_id_unique IF NOT EXISTS FOR (d:Device) REQUIRE d.device_id IS UNIQUE;

// Location
CREATE CONSTRAINT location_id_unique IF NOT EXISTS FOR (l:Location) REQUIRE l.location_id IS UNIQUE;

// Media
CREATE CONSTRAINT media_id_unique IF NOT EXISTS FOR (m:Media) REQUIRE m.media_id IS UNIQUE;

// Advertisement
CREATE CONSTRAINT ad_id_unique IF NOT EXISTS FOR (a:Advertisement) REQUIRE a.ad_id IS UNIQUE;

// AccessLog
CREATE CONSTRAINT accesslog_id_unique IF NOT EXISTS FOR (al:AccessLog) REQUIRE al.log_id IS UNIQUE;


// Existence Constraints

// User
CREATE CONSTRAINT user_id_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS NOT NULL;
CREATE CONSTRAINT user_username_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.username IS NOT NULL;
CREATE CONSTRAINT user_nome_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.nome IS NOT NULL;
CREATE CONSTRAINT user_privacidade_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.privacidade IS NOT NULL;
CREATE CONSTRAINT user_criado_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.criado_em IS NOT NULL;
CREATE CONSTRAINT user_senhahash_notnull IF NOT EXISTS FOR (u:User) REQUIRE u.senha_hash IS NOT NULL;

// Post
CREATE CONSTRAINT post_id_notnull IF NOT EXISTS FOR (p:Post) REQUIRE p.post_id IS NOT NULL;
CREATE CONSTRAINT post_criado_notnull IF NOT EXISTS FOR (p:Post) REQUIRE p.criado_em IS NOT NULL;

// Comment
CREATE CONSTRAINT comment_id_notnull IF NOT EXISTS FOR (c:Comment) REQUIRE c.comment_id IS NOT NULL;
CREATE CONSTRAINT comment_texto_notnull IF NOT EXISTS FOR (c:Comment) REQUIRE c.texto IS NOT NULL;
CREATE CONSTRAINT comment_criado_notnull IF NOT EXISTS FOR (c:Comment) REQUIRE c.criado_em IS NOT NULL;

// Community
CREATE CONSTRAINT community_id_notnull IF NOT EXISTS FOR (cm:Community) REQUIRE cm.community_id IS NOT NULL;

// Topic
CREATE CONSTRAINT topic_nome_notnull IF NOT EXISTS FOR (t:Topic) REQUIRE t.nome IS NOT NULL;

// Hashtag
CREATE CONSTRAINT hashtag_tag_notnull IF NOT EXISTS FOR (h:Hashtag) REQUIRE h.tag IS NOT NULL;

// Event
CREATE CONSTRAINT event_id_notnull IF NOT EXISTS FOR (e:Event) REQUIRE e.event_id IS NOT NULL;
CREATE CONSTRAINT event_titulo_notnull IF NOT EXISTS FOR (e:Event) REQUIRE e.titulo IS NOT NULL;
CREATE CONSTRAINT event_data_notnull IF NOT EXISTS FOR (e:Event) REQUIRE e.data_evento IS NOT NULL;

// Device
CREATE CONSTRAINT device_id_notnull IF NOT EXISTS FOR (d:Device) REQUIRE d.device_id IS NOT NULL;

// Location
CREATE CONSTRAINT location_id_notnull IF NOT EXISTS FOR (l:Location) REQUIRE l.location_id IS NOT NULL;

// Media
CREATE CONSTRAINT media_id_notnull IF NOT EXISTS FOR (m:Media) REQUIRE m.media_id IS NOT NULL;
CREATE CONSTRAINT media_url_notnull IF NOT EXISTS FOR (m:Media) REQUIRE m.url IS NOT NULL;

// Advertisement
CREATE CONSTRAINT ad_id_notnull IF NOT EXISTS FOR (a:Advertisement) REQUIRE a.ad_id IS NOT NULL;

// AccessLog
CREATE CONSTRAINT accesslog_id_notnull IF NOT EXISTS FOR (al:AccessLog) REQUIRE al.log_id IS NOT NULL;
CREATE CONSTRAINT accesslog_timestamp_notnull IF NOT EXISTS FOR (al:AccessLog) REQUIRE al.timestamp IS NOT NULL;
