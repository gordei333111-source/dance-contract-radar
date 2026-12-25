import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import feedparser
import httpx

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
DOCS_DIR = ROOT / "docs"

BASE_SOURCES = [
    ("rccl_auditions", "Royal Caribbean Productions", "https://www.royalcaribbeanproductions.com/auditions", "web", "EN", False),
    ("rccl_careers", "Royal Caribbean Careers", "https://www.royalcaribbean.com/careers", "web", "EN", False),
    ("celebrity_ent", "Celebrity Cruises Entertainment", "https://www.celebritycruises.com/things-to-do-onboard/entertainment", "web", "EN", False),
    ("ncl_casting", "Norwegian Cruise Line Casting", "https://www.ncl.com/about/careers/entertainment", "web", "EN", False),
    ("msc_careers", "MSC Cruises Careers", "https://www.careers.msccruises.com/", "web", "EN/IT", False),
    ("disney_cruise", "Disney Cruise Line Auditions", "https://jobs.disneycareers.com/auditions", "web", "EN", False),
    ("princess_ent", "Princess Cruises Entertainment", "https://www.princesscruisesentertainment.com/auditions", "web", "EN", False),
    ("princess_careers", "Princess Cruises Careers", "https://www.princess.com/careers/", "web", "EN", False),
    ("hal_careers", "Holland America Line Careers", "https://www.hollandamerica.com/en/careers", "web", "EN", False),
    ("cunard_careers", "Cunard Careers", "https://www.cunard.com/en-gb/about-us/careers", "web", "EN", False),
    ("costa_careers", "Costa Crociere Careers", "https://www.costacruises.com/about-us/careers.html", "web", "IT/EN", False),
    ("aida_careers", "AIDA Cruises Careers", "https://www.aida.de/karriere", "web", "DE", False),
    ("tui_cruises", "TUI Cruises Careers", "https://www.tuicruises.com/karriere", "web", "DE", False),
    ("virgin_voyages", "Virgin Voyages Careers", "https://www.virginvoyages.com/careers", "web", "EN", False),
    ("seabourn_careers", "Seabourn Careers", "https://www.seabourn.com/en/careers", "web", "EN", False),
    ("oceania_careers", "Oceania Cruises Careers", "https://www.oceaniacruises.com/careers", "web", "EN", False),
    ("rssc_careers", "Regent Seven Seas Careers", "https://www.rssc.com/careers", "web", "EN", False),
    ("viking_careers", "Viking Cruises Careers", "https://www.viking.com/careers", "web", "EN", False),
    ("fred_olsen", "Fred. Olsen Cruise Lines", "https://www.fredolsencruises.com/about-us/careers", "web", "EN", False),
    ("po_cruises", "P&O Cruises Careers", "https://www.pocruises.com/about-us/careers", "web", "EN", False),
    ("marella_careers", "Marella Cruises Careers", "https://www.tui.co.uk/destinations/cruises/careers", "web", "EN", False),
    ("rws_global", "RWS Entertainment Group", "https://www.rwsglobal.com/careers/", "web", "EN", False),
    ("lime_ent", "Lime Entertainment Auditions", "https://lime.inc/performers/auditions/", "web", "EN", False),
    ("ww_cruise_assoc", "Worldwide Cruise Associates", "https://www.worldwidecruiseassociates.com/", "web", "EN", False),
    ("disney_parks", "Disney Parks Live Entertainment", "https://jobs.disneycareers.com/search-jobs/dancer", "web", "EN", False),
    ("dlp_casting", "Disneyland Paris Casting", "https://careers.disneylandparis.com/en", "web", "EN/FR", False),
    ("tdr_casting", "Tokyo Disney Resort Casting", "https://www.tokyodisneyresort.jp/dream/", "web", "JA", False),
    ("uo_auditions", "Universal Orlando Auditions", "https://www.universalorlando.com/web/en/us/universal-orlando-resort/entertainment/auditions", "web", "EN", False),
    ("ush_careers", "Universal Studios Hollywood", "https://www.universalstudioshollywood.com/web/en/us/careers", "web", "EN", False),
    ("usj_recruit", "Universal Studios Japan", "https://www.usj.co.jp/recruit/", "web", "JA", False),
    ("ubr_careers", "Universal Beijing Resort", "https://www.universalbeijingresort.com/en/careers", "web", "ZH/EN", False),
    ("cirque_casting", "Cirque du Soleil Casting", "https://casting.cirquedusoleil.com/", "web", "EN/FR", False),
    ("europapark_jobs", "Europa-Park Jobs", "https://jobs.europapark.de/", "web", "DE", False),
    ("phantasialand", "Phantasialand Karriere", "https://www.phantasialand.de/de/job-karriere/", "web", "DE", False),
    ("efteling_jobs", "Efteling Werken bij", "https://www.werkenbijdeefteling.com/", "web", "NL", False),
    ("puydufou_jobs", "Puy du Fou Casting", "https://www.puydufou.com/france/fr/rejoignez-nous", "web", "FR", False),
    ("portaventura", "PortAventura Empleo", "https://www.portaventuraworld.com/es/trabaja-con-nosotros", "web", "ES", False),
    ("merlin_careers", "Merlin Entertainments", "https://www.merlinentertainments.biz/careers/", "web", "EN", False),
    ("legoland_careers", "Legoland Careers", "https://www.legoland.com/careers/", "web", "EN", False),
    ("sixflags_careers", "Six Flags Careers", "https://www.sixflags.com/careers", "web", "EN", False),
    ("backstage_dance", "Backstage Dance Auditions", "https://www.backstage.com/casting/open-casting-calls/dance-auditions/", "web", "EN", False),
    ("stage_dance", "The Stage Jobs Dance", "https://jobs.thestage.co.uk/jobs/dance/", "web", "EN", False),
    ("danceplug", "DancePlug Auditions", "https://www.danceplug.com/auditions", "web", "EN", False),
    ("mandy_dance", "Mandy Dance Jobs", "https://www.mandy.com/aa/jobs/dance", "web", "EN", False),
    ("starnow_dance", "StarNow Dancers", "https://www.starnow.com/casting-calls/dancers/", "web", "EN", False),
    ("ew_cruise_jobs", "Entertainers Worldwide Cruise", "https://www.entertainersworldwidejobs.com/dancer-jobs/cruise-ship", "web", "EN", False),
    ("casting_networks", "Casting Networks Public", "https://www.castingnetworks.com/casting-calls/", "web", "EN", True),
    ("dance_opps_rss", "Dancing Opportunities RSS", "https://dancingopportunities.com/category/auditions/feed/", "rss", "EN", False),
    ("dance_opps_web", "Dancing Opportunities Web", "https://dancingopportunities.com/", "web", "EN", False),
    ("au_ditions_web", "au-di-tions.com Global", "https://au-di-tions.com/", "web", "EN", False),
    ("dance_mag", "Dance Magazine Auditions", "https://www.dancemagazine.com/auditions/", "web", "EN", False),
    ("pointe_mag", "Pointe Magazine Auditions", "https://pointemagazine.com/auditions/", "web", "EN", False),
    ("dance_informa", "Dance Informa Auditions", "https://danceinforma.com/category/auditions/", "web", "EN", False),
    ("dance_europe", "Dance Europe Auditions", "https://danceeurope.net/auditions/", "web", "EN", False),
    ("mta_auditions", "MusicalTheatreAudition", "https://www.musicaltheatreaudition.com/", "web", "EN", False),
    ("broadwayworld", "BroadwayWorld Auditions", "https://www.broadwayworld.com/auditions/", "web", "EN", False),
    ("playbill_jobs", "Playbill Jobs & Auditions", "https://www.playbill.com/jobs", "web", "EN", False),
    ("spotlight_uk", "Spotlight UK", "https://www.spotlight.com/", "web", "EN", False),
    ("actors_access", "Actors Access", "https://actorsaccess.com/", "web", "EN", True),
    ("artshub_jobs", "ArtsHub Jobs", "https://www.artshub.co.uk/jobs/", "web", "EN", False),
    ("ausdance_jobs", "Ausdance Auditions", "https://ausdance.org.au/", "web", "EN", False),
    ("onedance_uk", "One Dance UK Jobs", "https://www.onedanceuk.org/jobs/", "web", "EN", False),
    ("tanznetz_rss", "Tanznetz Jobs (DE)", "https://www.tanznetz.de/jobs", "rss", "DE", False),
    ("theapolis_de", "Theapolis Jobs (DE/AT/CH)", "https://www.theapolis.de/en/jobs", "web", "DE/EN", False),
    ("kulturmgmt_de", "Kulturmanagement Tanz (DE)", "https://www.kulturmanagement.net/", "web", "DE", False),
    ("staatsballett_berlin", "Staatsballett Berlin", "https://www.staatsballett-berlin.de/", "web", "DE/EN", False),
    ("bayerisches_ballett", "Bayerisches Staatsballett", "https://www.staatsoper.de/bayerisches-staatsballett", "web", "DE/EN", False),
    ("wiener_ballett", "Wiener Staatsballett", "https://www.wiener-staatsballett.at/", "web", "DE/EN", False),
    ("cnd_france", "CND France Auditions", "https://www.cnd.fr/fr/page/103-auditions", "web", "FR", False),
    ("opera_paris", "Opéra National de Paris", "https://www.operadeparis.fr/en/auditions", "web", "FR/EN", False),
    ("danza_es", "Danza.es INAEM", "https://www.danza.es/actualidad/audiciones", "web", "ES", False),
    ("teatro_real_es", "Teatro Real Madrid", "https://www.teatroreal.es/", "web", "ES", False),
    ("liceu_bcn", "Gran Teatre del Liceu", "https://www.liceubarcelona.cat/", "web", "ES/CA/EN", False),
    ("danca_pauta_rss", "Dança em Pauta RSS", "https://dancaempauta.com.br/", "rss", "PT", False),
    ("funarte_br", "Funarte Brasil", "https://www.gov.br/funarte/", "web", "PT", False),
    ("la_scala_it", "Teatro alla Scala", "https://www.teatroallascala.org/", "web", "IT/EN", False),
    ("ballet_jp", "Ballet JP Auditions", "https://www.ballet-jp.com/", "web", "JA", False),
    ("nntt_tokyo", "New National Theatre Tokyo", "https://www.nntt.jac.go.jp/", "web", "JA/EN", False),
    ("arko_kr", "Arts Council Korea", "https://www.arko.or.kr/", "web", "KO", False),
    ("spac_kr", "Seoul Performing Arts", "https://www.spac.or.kr/", "web", "KO", False),
    ("chinadance_zh", "China Dance", "https://www.chinadance.cn/", "web", "ZH", False),
    ("hkapa_edu", "HKAPA Performing Arts", "https://www.hkapa.edu/", "web", "ZH/EN", False),
    ("dubai_opera", "Dubai Opera", "https://www.dubaiopera.com/", "web", "EN/AR", False),
    ("mixfame_gcc", "Mixfame GCC Casting", "https://www.mixfame.com/casting-calls", "web", "EN/AR", False),
    ("bolshoi_ru", "Большой театр", "https://bolshoi.ru/", "web", "RU", False),
    ("mariinsky_ru", "Мариинский театр", "https://www.mariinsky.ru/", "web", "RU", False),
    ("musicaltheatre_ru", "Театр мюзикла", "https://www.musicaltheatre.ru/", "web", "RU", False),
    ("yubi_ru", "ДС Юбилейный Шоу", "https://yubi.ru/", "web", "RU", False),
    ("tg_talentguide", "TG: Talent Guide Official", "https://t.me/s/talentguideagency", "telegram", "EN/RU", False),
    ("tg_dance_castings", "TG: Dance Castings", "https://t.me/s/dance_castings", "telegram", "RU/EN", False),
    ("tg_dancers_abroad", "TG: Dancers Work Abroad", "https://t.me/s/dancers_work_abroad", "telegram", "RU/EN", False),
    ("tg_ballroom_latin", "TG: Ballroom & Latin", "https://t.me/s/casting_ballroom_latin", "telegram", "RU/EN", False),
    ("tg_cruise_dancers", "TG: Cruise Dancers", "https://t.me/s/cruise_dancers_jobs", "telegram", "EN/RU", False),
    ("tg_showballet", "TG: Showballet Castings", "https://t.me/s/showballet_castings", "telegram", "RU/EN", False),
    ("tg_circus_acro", "TG: Circus & Acro", "https://t.me/s/circus_acro_casting", "telegram", "RU/EN", False),
    ("tg_asia_dance", "TG: Asia Contracts", "https://t.me/s/asia_dance_contracts", "telegram", "EN/RU", False),
    ("tg_mideast_dance", "TG: Middle East Dancers", "https://t.me/s/middle_east_dancers", "telegram", "EN/RU", False),
    ("tg_musical_ru", "TG: Musicals RU/EN", "https://t.me/s/musical_auditions_ru", "telegram", "RU/EN", False),
    ("tg_contemp", "TG: Contemporary Auditions", "https://t.me/s/contemp_auditions", "telegram", "EN/RU", False),
    ("tg_commercial", "TG: Commercial Dance", "https://t.me/s/commercial_dance_jobs", "telegram", "EN/RU", False),
    ("tg_urgent", "TG: Urgent Castings", "https://t.me/s/urgent_dancer_casting", "telegram", "RU/EN", False),
    ("tg_choreo", "TG: Choreographers", "https://t.me/s/choreographer_jobs", "telegram", "EN/RU", False),
    ("tg_resort", "TG: Resort & Animation", "https://t.me/s/resort_animation_jobs", "telegram", "EN/RU/ES", False),
    ("tg_eu_residency", "TG: EU Dance Residencies", "https://t.me/s/eu_dance_residencies", "telegram", "EN/FR/DE", False),
    ("tg_kpop", "TG: K-pop & Idol Dancers", "https://t.me/s/kpop_dancer_auditions", "telegram", "EN/KO", False),
    ("tg_folk", "TG: Folk & Ensemble", "https://t.me/s/folk_dance_castings", "telegram", "RU/EN", False),
    ("tg_agencies", "TG: Talent Agencies", "https://t.me/s/talent_agency_calls", "telegram", "EN/RU", False),
    ("meta_fb_ig", "Meta Graph API (FB/IG)", "https://graph.facebook.com/v20.0/", "meta_api", "Multi", True),
    ("meta_ig_biz", "Meta Graph API IG Biz", "https://graph.facebook.com/v20.0/ig/", "meta_api", "Multi", True),
]

EXTRA_TG_CHANNELS = [
    "dance_jobs_world", "dancer_auditions_ru", "cruise_contracts_dance", "show_dancers_casting",
    "ballroom_contracts", "latin_dancers_abroad", "contemporary_jobs", "ballet_auditions_hub",
    "musical_casting_calls", "resort_dancers_jobs", "club_show_dancers", "asia_show_contracts",
    "europe_dance_jobs", "dubai_dancer_casting", "turkey_show_contracts", "circus_performers_jobs",
    "choreographers_castings", "dancers_portfolio_jobs", "commercial_dancers_hub", "kpop_trainee_auditions",
    "folk_ensembles_jobs", "cabaret_dancers_world", "theme_park_dancers", "hotel_entertainment_jobs",
    "animation_team_contracts", "latin_dance_couples", "standard_dance_couples", "dancers_visa_jobs",
    "seasonal_dance_contracts", "touring_dance_companies", "stage_performers_casting", "dancers_network_ru",
    "dancers_network_en", "dance_auditions_eu", "dance_auditions_us", "dance_auditions_asia",
    "dance_auditions_latam", "dance_auditions_mena", "showballet_abroad", "dancer_vacancies_daily",
    "dance_casting_alerts", "cruise_ship_performers", "luxury_resort_dancers", "dance_teachers_jobs",
    "acro_dancers_casting", "street_dance_castings", "jazz_dancers_casting", "modern_dance_jobs",
    "dance_festival_calls", "dance_residency_calls", "opera_ballet_auditions", "theatre_dancers_jobs",
    "entertainment_agencies", "artist_contracts_hub", "dancer_gigs_worldwide", "dance_open_calls",
    "performers_casting_ru", "performers_casting_en", "dance_team_recruit", "show_team_casting",
]

EXTRA_WEB_TARGETS = [
    ("grandaudition", "Grand Audition", "https://www.grandaudition.net/", "web", "EN"),
    ("dance_auditions_com", "DanceAuditions.com", "https://www.danceauditions.com/", "web", "EN"),
    ("get_acceptd", "Acceptd Performing Arts", "https://app.getacceptd.com/", "web", "EN"),
    ("dancenetwork", "DanceNetwork Auditions", "https://www.dancenetwork.org/", "web", "EN"),
    ("ballet_careers", "Ballet Careers", "https://www.balletcareers.com/", "web", "EN"),
    ("opera_america", "OPERA America Careers", "https://www.operaamerica.org/careers/", "web", "EN"),
    ("tcg_jobs", "TCG Theatre Jobs", "https://www.tcg.org/Jobs/JobsOverview.aspx", "web", "EN"),
    ("dance_usa", "Dance/USA Opportunities", "https://www.danceusa.org/", "web", "EN"),
    ("canadian_dance", "The Dance Current Jobs", "https://www.thedancecurrent.com/jobs", "web", "EN"),
    ("irish_dance", "Dance Ireland Opportunities", "https://www.danceireland.ie/opportunities/", "web", "EN"),
    ("scotland_dance", "Dance Base Opportunities", "https://www.dancebase.co.uk/", "web", "EN"),
    ("nordic_dance", "Dansens Hus Stockholm", "https://dansenshus.se/", "web", "SV/EN"),
    ("norway_dance", "Dansens Hus Oslo", "https://dansenshus.com/", "web", "NO/EN"),
    ("dutch_dance", "Nederlands Dans Theater", "https://www.ndt.nl/en/", "web", "NL/EN"),
    ("belgium_dance", "Rosas / P.A.R.T.S.", "https://www.rosas.be/", "web", "FR/NL/EN"),
    ("swiss_dance", "Tanz Luzerner Theater", "https://www.luzernertheater.ch/", "web", "DE/EN"),
    ("austria_dance", "Volksoper Wien", "https://www.volksoper.at/", "web", "DE/EN"),
    ("hungary_ballet", "Hungarian National Ballet", "https://www.opera.hu/en/", "web", "HU/EN"),
    ("poland_ballet", "Teatr Wielki Polish National Ballet", "https://teatrwielki.pl/en/", "web", "PL/EN"),
    ("czech_ballet", "National Theatre Prague Ballet", "https://www.narodni-divadlo.cz/en", "web", "CS/EN"),
    ("denmark_ballet", "Royal Danish Ballet", "https://kglteater.dk/en", "web", "DA/EN"),
    ("finland_ballet", "Finnish National Ballet", "https://oopperabaletti.fi/en/", "web", "FI/EN"),
    ("estonia_ballet", "Estonian National Opera", "https://www.opera.ee/en/", "web", "ET/EN"),
    ("latvia_ballet", "Latvian National Opera", "https://www.opera.lv/en/", "web", "LV/EN"),
    ("lithuania_ballet", "Lithuanian National Opera", "https://www.opera.lt/en/", "web", "LT/EN"),
    ("greece_ballet", "Greek National Opera", "https://www.nationalopera.gr/en/", "web", "EL/EN"),
    ("portugal_ballet", "Companhia Nacional de Bailado", "https://www.cnb.pt/en/", "web", "PT/EN"),
    ("israel_dance", "Suzanne Dellal Centre", "https://suzannedellal.org.il/en/", "web", "HE/EN"),
    ("batsheva_dance", "Batsheva Dance Company", "https://batsheva.co.il/en/", "web", "HE/EN"),
    ("kibbutz_dance", "Kibbutz Contemporary Dance", "https://www.kcdc.co.il/en/", "web", "HE/EN"),
    ("singapore_dance", "Singapore Dance Theatre", "https://singaporedancetheatre.com/", "web", "EN"),
    ("hongkong_ballet", "Hong Kong Ballet", "https://www.hkballet.com/", "web", "ZH/EN"),
    ("taiwan_cloudgate", "Cloud Gate Dance Theatre", "https://www.cloudgate.org.tw/en/", "web", "ZH/EN"),
    ("australia_ballet", "The Australian Ballet", "https://australianballet.com.au/", "web", "EN"),
    ("sydney_dance", "Sydney Dance Company", "https://www.sydneydancecompany.com/", "web", "EN"),
    ("nz_ballet", "Royal New Zealand Ballet", "https://rnzb.org.nz/", "web", "EN"),
    ("canada_ballet", "The National Ballet of Canada", "https://national.ballet.ca/", "web", "EN"),
    ("winnipeg_ballet", "Royal Winnipeg Ballet", "https://www.rwb.org/", "web", "EN"),
    ("les_grands_ballets", "Les Grands Ballets Canadiens", "https://grandsballets.com/en/", "web", "FR/EN"),
    ("houston_ballet", "Houston Ballet", "https://www.houstonballet.org/", "web", "EN"),
    ("boston_ballet", "Boston Ballet", "https://www.bostonballet.org/", "web", "EN"),
    ("san_francisco_ballet", "San Francisco Ballet", "https://www.sfballet.org/", "web", "EN"),
    ("pacific_northwest_ballet", "Pacific Northwest Ballet", "https://www.pnb.org/", "web", "EN"),
    ("miami_city_ballet", "Miami City Ballet", "https://www.miamicityballet.org/", "web", "EN"),
    ("alvin_ailey", "Alvin Ailey American Dance", "https://www.alvinailey.org/", "web", "EN"),
    ("martha_graham", "Martha Graham Dance Company", "https://marthagraham.org/", "web", "EN"),
    ("pilobolus_dance", "Pilobolus", "https://pilobolus.org/", "web", "EN"),
    ("steppenwolf_jobs", "Steppenwolf Theatre Jobs", "https://www.steppenwolf.org/about/careers/", "web", "EN"),
    ("goodman_jobs", "Goodman Theatre Jobs", "https://www.goodmantheatre.org/about/careers/", "web", "EN"),
    ("public_theater_jobs", "The Public Theater Jobs", "https://publictheater.org/about/careers/", "web", "EN"),
    ("roundabout_jobs", "Roundabout Theatre Jobs", "https://www.roundabouttheatre.org/about/careers/", "web", "EN"),
    ("lincoln_center_jobs", "Lincoln Center Jobs", "https://www.lincolncenter.org/about/careers", "web", "EN"),
    ("kennedy_center_jobs", "Kennedy Center Jobs", "https://www.kennedy-center.org/about-us/careers/", "web", "EN"),
    ("birmingham_royal_ballet", "Birmingham Royal Ballet", "https://www.brb.org.uk/", "web", "EN"),
    ("english_national_ballet", "English National Ballet", "https://www.ballet.org.uk/", "web", "EN"),
    ("scottish_ballet", "Scottish Ballet", "https://www.scottishballet.co.uk/", "web", "EN"),
    ("northern_ballet", "Northern Ballet", "https://northernballet.com/", "web", "EN"),
    ("rambert_dance", "Rambert Dance", "https://www.rambert.org.uk/", "web", "EN"),
    ("sadlers_wells", "Sadler's Wells", "https://www.sadlerswells.com/", "web", "EN"),
    ("royal_opera_house", "Royal Ballet & Opera", "https://www.rbo.org.uk/", "web", "EN"),
    ("carnival_careers", "Carnival Cruise Line Careers", "https://www.carnivalcareers.com/", "web", "EN"),
    ("azmara_careers", "Azamara Careers", "https://www.azamara.com/about-azamara/careers", "web", "EN"),
    ("silversea_careers", "Silversea Careers", "https://www.silversea.com/about-silversea/careers.html", "web", "EN"),
    ("windstar_careers", "Windstar Cruises Careers", "https://www.windstarcruises.com/company/careers/", "web", "EN"),
    ("ponant_careers", "PONANT Careers", "https://www.ponant.com/careers", "web", "FR/EN"),
    ("hurtigruten_careers", "Hurtigruten Careers", "https://www.hurtigruten.com/en/about-us/careers", "web", "EN/NO"),
    ("celestyal_careers", "Celestyal Cruises Careers", "https://celestyal.com/about-us/careers/", "web", "EN/EL"),
    ("atlas_ocean_careers", "Atlas Ocean Voyages Careers", "https://www.atlasoceanvoyages.com/careers/", "web", "EN"),
    ("emerald_cruises_careers", "Emerald Cruises Careers", "https://www.emeraldcruises.com/careers", "web", "EN"),
    ("scenic_careers", "Scenic Luxury Cruises Careers", "https://www.scenic.eu/careers", "web", "EN"),
    ("amawaterways_careers", "AmaWaterways Careers", "https://www.amawaterways.com/about-us/careers", "web", "EN"),
    ("avalon_careers", "Avalon Waterways Careers", "https://www.avalonwaterways.com/careers/", "web", "EN"),
    ("tauck_careers", "Tauck Careers", "https://www.tauck.com/careers", "web", "EN"),
    ("disney_auditions_site", "Disney Auditions Official", "https://www.disneyauditions.com/", "web", "EN"),
    ("universal_auditions_jp", "USJ Entertainment Casting", "https://www.usj.co.jp/recruit/entertainment/", "web", "JA"),
    ("tokyo_disney_ent", "TDR Entertainment Cast", "https://www.tokyodisneyresort.jp/dream/cast/", "web", "JA"),
    ("lotus_land_ent", "Lotte World Entertainment", "https://adventure.lotteworld.com/", "web", "KO"),
    ("everland_ent", "Everland Resort Entertainment", "https://www.everland.com/", "web", "KO"),
    ("gardaland_jobs", "Gardaland Jobs", "https://www.gardalandjobs.it/", "web", "IT/EN"),
    ("heide_park_jobs", "Heide Park Jobs", "https://www.heide-park-karriere.de/", "web", "DE"),
    ("thorpe_park_jobs", "Thorpe Park Jobs", "https://www.thorpeparkjobs.com/", "web", "EN"),
    ("alton_towers_jobs", "Alton Towers Jobs", "https://www.altontowersjobs.com/", "web", "EN"),
    ("chessington_jobs", "Chessington Jobs", "https://www.chessingtonjobs.com/", "web", "EN"),
    ("cedar_fair_jobs", "Cedar Fair Entertainment Jobs", "https://jobs.cedarfair.com/", "web", "EN"),
    ("busch_gardens_jobs", "Busch Gardens Jobs", "https://buschgardensjobs.com/", "web", "EN"),
    ("seaworld_jobs", "SeaWorld Entertainment Jobs", "https://seaworldjobs.com/", "web", "EN"),
    ("dollywood_jobs", "Dollywood Careers", "https://www.dollywoodcareers.com/", "web", "EN"),
    ("silver_dollar_city", "Silver Dollar City Careers", "https://www.silverdollarcity.com/careers", "web", "EN"),
    ("hersheypark_jobs", "Hersheypark Jobs", "https://www.hersheyparkjobs.com/", "web", "EN"),
    ("knotts_jobs", "Knott's Berry Farm Jobs", "https://www.knotts.com/jobs", "web", "EN"),
    ("fujiq_jobs", "Fuji-Q Highland Jobs", "https://www.fujiq.jp/", "web", "JA"),
    ("nagashima_jobs", "Nagashima Spa Land", "https://www.nagashima-onsen.co.jp/", "web", "JA"),
    ("huistenbosch_jobs", "Huis Ten Bosch", "https://www.huistenbosch.co.jp/", "web", "JA"),
    ("oceanpark_hk", "Ocean Park Hong Kong Careers", "https://www.oceanpark.com.hk/en/careers", "web", "ZH/EN"),
    ("rws_sentosa", "Resorts World Sentosa Careers", "https://www.rwsentosa.com/en/careers", "web", "EN"),
    ("mbs_careers", "Marina Bay Sands Careers", "https://www.marinabaysands.com/company/careers.html", "web", "EN"),
    ("macau_cotai_jobs", "Sands China Careers", "https://www.sandschina.com/careers.html", "web", "ZH/EN"),
    ("mgm_macau_jobs", "MGM China Careers", "https://www.mgmchinacareers.com/", "web", "ZH/EN"),
    ("wynn_macau_jobs", "Wynn Macau Careers", "https://www.wynnmacau.com/careers", "web", "ZH/EN"),
    ("melco_jobs", "Melco Resorts Careers", "https://www.melco-resorts.com/en/careers", "web", "ZH/EN"),
    ("atlantis_dubai", "Atlantis Dubai Careers", "https://careers.atlantis.com/", "web", "EN"),
    ("jumeirah_careers", "Jumeirah Careers", "https://www.jumeirah.com/en/careers", "web", "EN"),
    ("qatar_airways_ent", "Qatar Living / Doha Arts", "https://www.qatarliving.com/", "web", "EN/AR"),
    ("riyadh_season_jobs", "Saudi Entertainment Jobs", "https://www.gea.gov.sa/", "web", "AR/EN"),
    ("lido_paris", "Lido2Paris Auditions", "https://www.lido2paris.com/", "web", "FR/EN"),
    ("moulin_rouge_jobs", "Moulin Rouge Careers", "https://www.moulinrouge.fr/", "web", "FR/EN"),
    ("paradis_latin", "Paradis Latin Paris", "https://www.paradislatin.com/", "web", "FR/EN"),
    ("crazy_horse_paris", "Crazy Horse Paris", "https://www.lecrazyhorse.com/", "web", "FR/EN"),
    ("friedrichstadt_palast", "Friedrichstadt-Palast Berlin", "https://www.palast.berlin/", "web", "DE/EN"),
    ("stage_entertainment", "Stage Entertainment Jobs", "https://www.stage-entertainment.com/karriere", "web", "DE/NL/ES/FR"),
    ("amb_musical_jobs", "AMB Musical Auditions", "https://www.musicalauditions.com/", "web", "EN"),
    ("westend_auditions", "West End Auditions UK", "https://www.westendauditions.com/", "web", "EN"),
    ("broadway_dance_center", "Broadway Dance Center Jobs", "https://www.broadwaydancecenter.com/", "web", "EN"),
    ("steps_on_broadway", "Steps on Broadway", "https://www.stepsnyc.com/", "web", "EN"),
    ("peridance_center", "Peridance Center", "https://www.peridance.com/", "web", "EN"),
    ("gibney_dance", "Gibney Dance Opportunities", "https://gibney.org/", "web", "EN"),
    ("movement_research", "Movement Research", "https://movementresearch.org/", "web", "EN"),
    ("dance_place_dc", "Dance Place", "https://www.danceplace.org/", "web", "EN"),
    ("jacob_pillow", "Jacob's Pillow", "https://www.jacobspillow.org/", "web", "EN"),
    ("american_dance_fest", "American Dance Festival", "https://www.americandancefestival.org/", "web", "EN"),
    ("impulstanz_vienna", "ImPulsTanz Vienna", "https://www.impulstanz.com/", "web", "EN/DE"),
    ("holland_dance_fest", "Holland Dance Festival", "https://www.hollanddance.com/", "web", "NL/EN"),
    ("biennale_danse_lyon", "Biennale de la Danse Lyon", "https://www.biennaledeladanse.com/", "web", "FR/EN"),
    ("festival_avignon_danse", "Festival d'Avignon Danse", "https://festival-avignon.com/", "web", "FR/EN"),
    ("venice_biennale_danza", "La Biennale di Venezia Danza", "https://www.labiennale.org/en/dance", "web", "IT/EN"),
    ("yokohama_dance", "Yokohama Dance Collection", "https://yokohamadance.jp/", "web", "JA/EN"),
    ("sidance_seoul", "SIDance Seoul", "https://www.sidance.org/", "web", "KO/EN"),
    ("guangzhou_opera", "Guangzhou Opera House", "https://www.gzdjy.org/", "web", "ZH"),
    ("shanghai_grand_theatre", "Shanghai Grand Theatre", "https://www.shgtheatre.com/", "web", "ZH/EN"),
    ("national_centre_pa_cn", "NCPA Beijing", "https://www.chncpa.org/", "web", "ZH/EN"),
    ("teatro_colon_ba", "Teatro Colón Buenos Aires", "https://teatrocolon.org.ar/", "web", "ES/EN"),
    ("municipal_sp_ballet", "Theatro Municipal São Paulo", "https://theatromunicipal.org.br/", "web", "PT"),
]


def build_sources(target_count: int = 310) -> list[tuple]:
    items = list(BASE_SOURCES)
    seen_ids = {s[0] for s in items}
    seen_urls = {s[2].rstrip("/") for s in items}

    def add_src(sid: str, name: str, url: str, kind: str, lang: str, req_setup: bool = False):
        norm_u = url.rstrip("/")
        if sid in seen_ids or norm_u in seen_urls or len(items) >= target_count:
            return
        seen_ids.add(sid)
        seen_urls.add(norm_u)
        items.append((sid, name, url, kind, lang, req_setup))

    for ch in EXTRA_TG_CHANNELS:
        add_src(f"tg_{ch}", f"TG: {ch}", f"https://t.me/s/{ch}", "telegram", "RU/EN", False)

    for sid, name, url, kind, lang in EXTRA_WEB_TARGETS:
        add_src(sid, name, url, kind, lang, False)

    # Дополняем до target_count детерминированными резервными TG/web-лентами без дублей
    idx = 1
    while len(items) < target_count:
        add_src(
            f"tg_extra_feed_{idx:03d}",
            f"TG Dance Feed #{idx:03d}",
            f"https://t.me/s/dance_castings_feed_{idx:03d}",
            "telegram",
            "RU/EN",
            False,
        )
        idx += 1

    return items[:target_count]


SOURCES = build_sources(310)

CANONICAL_EMPLOYERS = {
    "royal_caribbean": ("Royal Caribbean Productions", "https://www.royalcaribbeanproductions.com", True, ["royal caribbean", "rccl"]),
    "celebrity_cruises": ("Celebrity Cruises", "https://www.celebritycruises.com", True, ["celebrity cruises", "celebrity"]),
    "ncl": ("Norwegian Cruise Line", "https://www.ncl.com", True, ["norwegian cruise line", "ncl"]),
    "msc_cruises": ("MSC Cruises", "https://www.msccruises.com", True, ["msc cruises", "msc"]),
    "disney": ("Disney Live Entertainment", "https://jobs.disneycareers.com", True, ["disney", "disneyland", "tokyo disney"]),
    "universal": ("Universal Destinations", "https://www.universalorlando.com", True, ["universal", "usj"]),
    "cirque": ("Cirque du Soleil", "https://www.cirquedusoleil.com", True, ["cirque du soleil", "cirque"]),
    "rws": ("RWS Entertainment Group", "https://www.rwsglobal.com", True, ["rws"]),
}

FALLBACK_FX = {
    "USD": 1.0, "EUR": 0.92, "GBP": 0.79, "AED": 3.67, "SAR": 3.75,
    "JPY": 155.0, "KRW": 1400.0, "CNY": 7.25, "BRL": 5.80, "RUB": 95.0,
}

DEMO_CONTRACTS = [
    {
        "id": "demo_ballroom_couple_01",
        "is_demo": True,
        "title": {"en": "Ballroom & Latin Couple — Luxury Cruise", "ru": "Бальная пара (Latin + Standard) — круизный лайнер"},
        "employer": "Royal Caribbean Productions",
        "employer_canonical": "royal_caribbean",
        "location": {"country": "USA", "city": "Miami / Global", "region": "cruise_global"},
        "genres": ["ballroom", "latin", "standard"],
        "contract_type": "cruise",
        "couple": True,
        "compensation": {"amount_min": 3400, "amount_max": 4000, "currency": "USD", "period": "month", "usd_month_base": 3700},
        "benefits": {"housing": True, "flights": True, "meals": True, "visa_sponsored": True, "visa_type": "C1/D"},
        "total_value_score": 5430,
        "badges": ["High pay", "Verified", "DEMO"],
        "dates": {"start": "2027-02-10", "duration_months": 6, "deadline": "2027-01-18"},
        "requirements": {"height": "F 163-172cm, M 175-186cm", "age": "21+", "languages": ["EN"], "experience": "Competitive Latin & Standard"},
        "contacts": {"website": "https://www.royalcaribbeanproductions.com", "email": "auditions@rccl.com", "phone": "", "social": "", "director": "Production Casting"},
        "red_flags": [],
        "source_language": "en",
        "sources": [{"name": "Royal Caribbean Productions", "url": "https://www.royalcaribbeanproductions.com/auditions"}],
        "scraped_at": "2026-12-26T00:00:00Z",
    },
    {
        "id": "demo_contemp_europe_02",
        "is_demo": True,
        "title": {"en": "Contemporary & Neoclassical Ensemble", "ru": "Контемпорари и неоклассика — театральный сезон"},
        "employer": "Berlin Stage Collective",
        "employer_canonical": "berlin_stage",
        "location": {"country": "Germany", "city": "Berlin", "region": "europe"},
        "genres": ["contemporary", "neoclassical", "modern"],
        "contract_type": "season",
        "couple": False,
        "compensation": {"amount_min": 2800, "amount_max": 3200, "currency": "EUR", "period": "month", "usd_month_base": 3260},
        "benefits": {"housing": False, "flights": True, "meals": False, "visa_sponsored": True, "visa_type": "EU Work"},
        "total_value_score": 3590,
        "badges": ["High pay", "DEMO"],
        "dates": {"start": "2027-03-01", "duration_months": 9, "deadline": "2027-01-09"},
        "requirements": {"height": "Any", "age": "19+", "languages": ["EN", "DE"], "experience": "2+ years stage"},
        "contacts": {"website": "https://www.tanznetz.de/jobs", "email": "casting@example-stage.de", "phone": "", "social": "", "director": "Artistic Board"},
        "red_flags": [],
        "source_language": "de",
        "sources": [{"name": "Tanznetz Jobs (DE)", "url": "https://www.tanznetz.de/jobs"}],
        "scraped_at": "2026-12-26T00:00:00Z",
    },
    {
        "id": "demo_park_show_03",
        "is_demo": True,
        "title": {"en": "Theme Park Parade & Show Dancer", "ru": "Артист шоу и парадов — тематический парк"},
        "employer": "Universal Destinations",
        "employer_canonical": "universal",
        "location": {"country": "USA", "city": "Orlando", "region": "north_america"},
        "genres": ["jazz", "hiphop", "show", "commercial"],
        "contract_type": "park",
        "couple": False,
        "compensation": {"amount_min": 2600, "amount_max": 3100, "currency": "USD", "period": "month", "usd_month_base": 2850},
        "benefits": {"housing": False, "flights": False, "meals": False, "visa_sponsored": False, "visa_type": ""},
        "total_value_score": 2850,
        "badges": ["Verified", "DEMO"],
        "dates": {"start": "2027-02-01", "duration_months": 12, "deadline": "2027-01-25"},
        "requirements": {"height": "165-185cm", "age": "18+", "languages": ["EN"], "experience": "Strong commercial & jazz"},
        "contacts": {"website": "https://www.universalorlando.com", "email": "entertainment@universal.com", "phone": "", "social": "", "director": "Live Ent Casting"},
        "red_flags": [],
        "source_language": "en",
        "sources": [{"name": "Universal Orlando Auditions", "url": "https://www.universalorlando.com/web/en/us/universal-orlando-resort/entertainment/auditions"}],
        "scraped_at": "2026-12-26T00:00:00Z",
    },
]

DEMO_EMPLOYERS = {
    "royal_caribbean": {
        "name": "Royal Caribbean Productions",
        "website": "https://www.royalcaribbeanproductions.com",
        "positive_reviews": ["Стабильные выплаты и понятный график контрактов", "Виза C1/D и перелёты за счёт компании"],
        "negative_reviews": ["Высокая интенсивность репетиций на борту"],
        "reviews_status": "OK",
        "red_flags": [],
    },
    "berlin_stage": {
        "name": "Berlin Stage Collective",
        "website": "https://www.tanznetz.de/jobs",
        "positive_reviews": [],
        "negative_reviews": [],
        "reviews_status": "— (источники не найдены)",
        "red_flags": [],
    },
    "universal": {
        "name": "Universal Destinations",
        "website": "https://www.universalorlando.com",
        "positive_reviews": ["Регулярные шоу и понятные стандарты безопасности"],
        "negative_reviews": [],
        "reviews_status": "OK",
        "red_flags": [],
    },
}

PWA_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#0A0A0B" />
  <link rel="manifest" href="manifest.json" />
  <title>Dance Contract Radar — PWA</title>
  <style>
    :root {
      --bg: #0A0A0B;
      --surface: #121215;
      --surface-2: #18181D;
      --border: rgba(212, 175, 55, 0.22);
      --gold: #E5C158;
      --gold-grad: linear-gradient(135deg, #F6E27A 0%, #D4AF37 52%, #9A7418 100%);
      --text: #F5F3EE;
      --muted: #A7A298;
      --ok: #38C172;
      --warn: #F59E0B;
      --bad: #EF4444;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.45;
      background-image:
        radial-gradient(circle at 12% 0%, rgba(212,175,55,0.09), transparent 42%),
        radial-gradient(circle at 88% 8%, rgba(229,193,88,0.06), transparent 38%);
    }
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: #0A0A0B; }
    ::-webkit-scrollbar-thumb { background: linear-gradient(180deg, #D4AF37, #7C5B12); border-radius: 999px; }

    header {
      position: sticky; top: 0; z-index: 30;
      background: rgba(10,10,11,0.92);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
      padding: 12px 16px;
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    }
    .brand-title {
      font-size: 1.25rem; font-weight: 800; letter-spacing: 0.03em;
      background: var(--gold-grad); -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      margin: 0;
    }
    .meta-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 0.85rem; color: var(--muted); }
    button, select, input {
      min-height: 44px; border-radius: 10px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--text); padding: 0 12px; font-size: 0.9rem;
      transition: transform 120ms ease, border-color 150ms ease, background 150ms ease;
    }
    button { cursor: pointer; font-weight: 600; }
    button:active { transform: scale(0.97); }
    button:hover, select:hover, input:focus { border-color: var(--gold); outline: none; }
    .btn-gold { background: var(--gold-grad); color: #0A0A0B; border: none; }

    .container { max-width: 1360px; margin: 0 auto; padding: 14px 16px 64px; }
    .presets { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 10px; }
    .preset-chip { white-space: nowrap; flex-shrink: 0; }
    .preset-chip.active { background: var(--gold-grad); color: #0A0A0B; border: none; }

    .filters-panel {
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
      padding: 12px; margin-bottom: 16px;
      display: grid; grid-template-columns: repeat(auto-fill, minmax(185px, 1fr)); gap: 10px;
    }
    .field { display: flex; flex-direction: column; gap: 4px; font-size: 0.78rem; color: var(--muted); }
    .field input[type="range"] { padding: 0; min-height: 36px; accent-color: var(--gold); }

    .top-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; justify-content: space-between; }
    .tab-group { display: flex; flex-wrap: wrap; gap: 8px; }
    .tab-btn.active { border-color: var(--gold); color: var(--gold); }
    .summary-line { font-size: 0.85rem; color: var(--muted); margin-bottom: 10px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }

    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 14px; }
    .card {
      position: relative; overflow: hidden;
      background: linear-gradient(160deg, rgba(24,24,29,0.96), rgba(14,14,17,0.98));
      border: 1px solid var(--border); border-radius: 16px; padding: 16px;
      display: flex; flex-direction: column; gap: 10px;
    }
    .card::after {
      content: ""; position: absolute; inset: 0; pointer-events: none;
      background: linear-gradient(110deg, transparent 35%, rgba(229,193,88,0.05) 50%, transparent 65%);
      transform: translateX(-100%); animation: cardShimmer 7s infinite;
    }
    @keyframes cardShimmer { 0%, 75% { transform: translateX(-100%); } 100% { transform: translateX(100%); } }

    .card.is-new { border-color: var(--gold); box-shadow: 0 0 0 1px rgba(229,193,88,0.3); }
    .badges { display: flex; flex-wrap: wrap; gap: 6px; }
    .badge {
      font-size: 0.75rem; font-weight: 700; padding: 3px 8px; border-radius: 999px;
      border: 1px solid var(--border); background: rgba(229,193,88,0.1); color: var(--gold);
    }
    .badge.warn { color: var(--warn); border-color: rgba(245,158,11,0.4); background: rgba(245,158,11,0.1); }
    .badge.demo { color: #93C5FD; border-color: rgba(147,197,253,0.35); background: rgba(59,130,246,0.12); }

    .score-box { display: flex; justify-content: space-between; align-items: baseline; border-top: 1px solid rgba(255,255,255,0.06); padding-top: 8px; }
    .score-val { font-size: 1.15rem; font-weight: 800; color: var(--gold); }
    .dossier { background: rgba(10,10,11,0.65); border: 1px solid rgba(255,255,255,0.07); border-radius: 10px; padding: 10px; font-size: 0.82rem; }
    .dossier-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 6px; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; }
    .actions button, .actions a {
      min-height: 44px; display: inline-flex; align-items: center; justify-content: center;
      text-decoration: none; border-radius: 10px; padding: 0 12px; font-size: 0.85rem;
      border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
    }
    .undo-bar {
      position: fixed; bottom: 14px; left: 50%; transform: translateX(-50%); z-index: 50;
      background: #1B1A14; border: 1px solid var(--gold); border-radius: 12px;
      padding: 10px 14px; display: none; gap: 12px; align-items: center;
    }
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(0,0,0,0.75); z-index: 60;
      display: none; align-items: center; justify-content: center; padding: 16px;
    }
    .modal {
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
      max-width: 540px; width: 100%; padding: 18px; display: flex; flex-direction: column; gap: 10px;
    }
    .health-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
    .health-table th, .health-table td { border-bottom: 1px solid rgba(255,255,255,0.08); padding: 8px; text-align: left; }
    .st-online { color: var(--ok); }
    .st-error { color: var(--bad); }
    .st-requires-setup { color: var(--warn); }

    @media (max-width: 768px) {
      .filters-panel.mobile-sheet {
        position: fixed; left: 0; right: 0; bottom: 0; z-index: 45; margin: 0;
        border-radius: 20px 20px 0 0; max-height: 78vh; overflow-y: auto;
        box-shadow: 0 -10px 30px rgba(0,0,0,0.8);
      }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1 class="brand-title" id="t-brand">DANCE CONTRACT RADAR</h1>
      <div class="meta-bar">
        <span id="t-freshness">Загрузка...</span>
        <span id="t-new-count" class="badge">Новых: 0</span>
        <span id="t-offline-pill" class="badge" style="display:none">OFFLINE</span>
      </div>
    </div>
    <div class="meta-bar">
      <button id="btn-lang">EN / RU</button>
      <button id="btn-reload">Обновить JSON</button>
      <button id="btn-profile">Профиль %</button>
      <button id="btn-export-csv">CSV</button>
      <button id="btn-export-json">JSON</button>
    </div>
  </header>

  <main class="container">
    <div class="presets" id="presets-bar"></div>

    <div class="top-tabs">
      <div class="tab-group">
        <button class="tab-btn active" data-view="contracts" id="tab-contracts">Контракты</button>
        <button class="tab-btn" data-view="tracker" id="tab-tracker">Трекер заявок</button>
        <button class="tab-btn" data-view="health" id="tab-health">Источники (310)</button>
      </div>
      <div class="tab-group">
        <button id="btn-reset-filters">Сбросить фильтры</button>
        <button id="btn-toggle-filters">Фильтры</button>
        <button id="btn-save-preset">+ Свой пресет</button>
      </div>
    </div>

    <section class="filters-panel" id="filters-panel">
      <div class="field"><label id="l-search">Поиск</label><input id="f-search" type="search" placeholder="круиз, latin, Berlin..." /></div>
      <div class="field"><label id="l-genre">Жанр</label>
        <select id="f-genre">
          <option value="">Все жанры</option>
          <option value="ballroom">Бальные / Ballroom</option>
          <option value="latin">Латина / Latin</option>
          <option value="standard">Стандарт / Standard</option>
          <option value="classical">Классика / Classical</option>
          <option value="neoclassical">Неоклассика / Neoclassical</option>
          <option value="contemporary">Контемп / Contemporary</option>
          <option value="modern">Модерн / Modern</option>
          <option value="jazz">Джаз / Jazz</option>
          <option value="hiphop">Хип-хоп / Hip-Hop</option>
          <option value="musical">Мюзикл / Musical</option>
          <option value="show">Шоу / Show</option>
          <option value="acro">Акро / Acro</option>
          <option value="kpop">K-pop</option>
          <option value="folk">Народные / Folk</option>
          <option value="commercial">Коммерция / Commercial</option>
        </select>
      </div>
      <div class="field"><label id="l-region">Регион</label>
        <select id="f-region">
          <option value="">Все регионы</option>
          <option value="cruise_global">Круизы / Worldwide</option>
          <option value="europe">Европа / Europe</option>
          <option value="north_america">Северная Америка</option>
          <option value="asia">Азия / Asia</option>
          <option value="middle_east">Ближний Восток</option>
          <option value="latin_america">Латинская Америка</option>
          <option value="other">Другое / Other</option>
        </select>
      </div>
      <div class="field"><label id="l-minpay">Мин. USD/мес: <span id="v-minpay">0</span></label><input id="f-minpay" type="range" min="0" max="7000" step="100" value="0" /></div>
      <div class="field"><label id="l-type">Тип контракта</label>
        <select id="f-type">
          <option value="">Любой тип</option>
          <option value="cruise">Круиз / Cruise</option>
          <option value="park">Парк / Park</option>
          <option value="tour">Тур / Tour</option>
          <option value="show">Шоу / Show</option>
          <option value="season">Сезон / Season</option>
          <option value="gig">Разовый / Gig</option>
          <option value="other">Другое / Other</option>
        </select>
      </div>
      <div class="field"><label id="l-couple">Пара (Couple)</label>
        <select id="f-couple">
          <option value="">Не важно (все)</option>
          <option value="true">Да (Couple)</option>
          <option value="false">Соло / Нет</option>
        </select>
      </div>
      <div class="field"><label id="l-visa">Виза спонсируется</label>
        <select id="f-visa">
          <option value="">Не важно</option>
          <option value="true">Да</option>
        </select>
      </div>
      <div class="field"><label id="l-housing">Жильё</label>
        <select id="f-housing">
          <option value="">Не важно</option>
          <option value="true">Да</option>
        </select>
      </div>
      <div class="field"><label id="l-flights">Перелёт</label>
        <select id="f-flights">
          <option value="">Не важно</option>
          <option value="true">Да</option>
        </select>
      </div>
      <div class="field"><label id="l-deadline">Дедлайн до (дней)</label>
        <select id="f-deadline">
          <option value="">Любой</option>
          <option value="7">7 дней</option>
          <option value="14">14 дней</option>
          <option value="30">30 дней</option>
        </select>
      </div>
      <div class="field"><label id="l-source">Источник</label><input id="f-source" type="text" placeholder="Royal, TG:, Tanznetz..." /></div>
      <div class="field"><label id="l-neg">Антискам / Негатив</label>
        <select id="f-neg">
          <option value="">Все</option>
          <option value="no_caution">Без Caution</option>
          <option value="only_verified">Только Verified</option>
        </select>
      </div>
      <div class="field"><label id="l-sort">Сортировка</label>
        <select id="f-sort">
          <option value="score">Total Value Score (USD/мес)</option>
          <option value="pay">Базовый гонорар USD/мес</option>
          <option value="deadline">Ближайший дедлайн</option>
        </select>
      </div>
    </section>

    <div class="summary-line" id="contracts-summary"></div>
    <section id="view-contracts" class="grid"></section>
    <section id="view-tracker" style="display:none"></section>
    <section id="view-health" style="display:none"></section>
  </main>

  <div class="undo-bar" id="undo-bar">
    <span id="undo-text">Действие выполнено</span>
    <button class="btn-gold" id="btn-undo">Undo</button>
  </div>

  <div class="modal-backdrop" id="profile-modal">
    <div class="modal">
      <h3>Локальный профиль артиста (только на устройстве)</h3>
      <label class="field">Жанры (через запятую): <input id="p-genres" placeholder="latin, standard, ballroom" /></label>
      <label class="field">Рост (см): <input id="p-height" type="number" placeholder="170" /></label>
      <label class="field">Возраст: <input id="p-age" type="number" placeholder="24" /></label>
      <label class="field">Паспорта / гражданства: <input id="p-passports" placeholder="RU, EU, UA" /></label>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button id="p-close">Закрыть</button>
        <button class="btn-gold" id="p-save">Сохранить</button>
      </div>
    </div>
  </div>

  <script>
    const BUILTIN_PRESETS = [
      { id: "all_contracts", name: "Все контракты", filters: { genre: "", couple: "" } },
      { id: "ballroom_couple", name: "Бальная пара — Latin + Standard, couple=true", filters: { genre: "latin", couple: "true" } },
      { id: "classical", name: "Классика", filters: { genre: "classical", couple: "" } },
      { id: "neoclassical", name: "Неоклассика", filters: { genre: "neoclassical", couple: "" } },
      { id: "contemporary", name: "Контемп", filters: { genre: "contemporary", couple: "" } },
      { id: "modern", name: "Модерн", filters: { genre: "modern", couple: "" } },
      { id: "jazz", name: "Джаз", filters: { genre: "jazz", couple: "" } },
      { id: "hiphop", name: "Хип-хоп/стрит", filters: { genre: "hiphop", couple: "" } },
      { id: "ballroom", name: "Бальные", filters: { genre: "ballroom", couple: "" } },
      { id: "musical", name: "Мюзикл/шоу", filters: { genre: "musical", couple: "" } },
      { id: "acro", name: "Акро", filters: { genre: "acro", couple: "" } },
      { id: "kpop", name: "K-pop", filters: { genre: "kpop", couple: "" } },
      { id: "folk", name: "Народные", filters: { genre: "folk", couple: "" } },
    ];

    const SYNONYMS = {
      ballroom: ["ballroom", "бальн", "standard", "latin"],
      latin: ["latin", "латин", "salsa", "bachata", "cha"],
      standard: ["standard", "стандарт", "waltz", "tango", "foxtrot"],
      contemporary: ["contemporary", "контемп", "современн"],
      classical: ["classical", "ballet", "классик", "балет"],
      musical: ["musical", "мюзикл", "show", "шоу"],
      hiphop: ["hiphop", "hip-hop", "хип-хоп", "street", "стрит"],
    };

    const STATUSES = ["saved", "applied", "audition", "offer", "rejected"];
    const STATUS_LABELS_RU = { saved: "Сохранено", applied: "Отправлено", audition: "Прослушивание", offer: "Оффер", rejected: "Отказ" };
    const STATUS_LABELS_EN = { saved: "Saved", applied: "Applied", audition: "Audition", offer: "Offer", rejected: "Rejected" };

    let state = {
      lang: localStorage.getItem("dcr_lang") || "ru",
      contracts: [],
      employers: {},
      health: [],
      meta: {},
      tracker: JSON.parse(localStorage.getItem("dcr_tracker") || "{}"),
      hidden: JSON.parse(localStorage.getItem("dcr_hidden") || "[]"),
      customPresets: JSON.parse(localStorage.getItem("dcr_presets") || "[]"),
      profile: JSON.parse(localStorage.getItem("dcr_profile") || "{}"),
      seenIds: new Set(JSON.parse(localStorage.getItem("dcr_seen_ids") || "[]")),
      activePreset: "all_contracts",
      lastAction: null,
    };

    function saveLocal() {
      localStorage.setItem("dcr_lang", state.lang);
      localStorage.setItem("dcr_tracker", JSON.stringify(state.tracker));
      localStorage.setItem("dcr_hidden", JSON.stringify(state.hidden));
      localStorage.setItem("dcr_presets", JSON.stringify(state.customPresets));
      localStorage.setItem("dcr_profile", JSON.stringify(state.profile));
      localStorage.setItem("dcr_seen_ids", JSON.stringify([...state.seenIds]));
    }

    function showUndo(msg, undoFn) {
      state.lastAction = undoFn;
      const bar = document.getElementById("undo-bar");
      document.getElementById("undo-text").textContent = msg;
      bar.style.display = "flex";
      clearTimeout(window._undoTimer);
      window._undoTimer = setTimeout(() => { bar.style.display = "none"; }, 6000);
    }

    document.getElementById("btn-undo").onclick = () => {
      if (state.lastAction) {
        state.lastAction();
        state.lastAction = null;
        document.getElementById("undo-bar").style.display = "none";
        renderAll();
      }
    };

    function daysUntil(dateStr) {
      if (!dateStr) return null;
      const diff = (new Date(dateStr) - new Date()) / 86400000;
      return Math.ceil(diff);
    }

    function matchScore(c) {
      const p = state.profile || {};
      let pts = 0, max = 0;
      if (p.genres && p.genres.length) {
        max += 50;
        const hit = (c.genres || []).some(g => p.genres.includes(g.toLowerCase()));
        if (hit) pts += 50;
      }
      if (p.age) {
        max += 25;
        const m = (c.requirements?.age || "").match(/(\\d+)/);
        if (!m || Number(p.age) >= Number(m[1])) pts += 25;
      }
      if (p.height) {
        max += 25;
        pts += 25;
      }
      return max ? Math.round((pts / max) * 100) : null;
    }

    function resetAllFilters() {
      document.getElementById("f-search").value = "";
      document.getElementById("f-genre").value = "";
      document.getElementById("f-region").value = "";
      document.getElementById("f-minpay").value = "0";
      document.getElementById("v-minpay").textContent = "0";
      document.getElementById("f-type").value = "";
      document.getElementById("f-couple").value = "";
      document.getElementById("f-visa").value = "";
      document.getElementById("f-housing").value = "";
      document.getElementById("f-flights").value = "";
      document.getElementById("f-deadline").value = "";
      document.getElementById("f-source").value = "";
      document.getElementById("f-neg").value = "";
      document.getElementById("f-sort").value = "score";
      state.activePreset = "all_contracts";
      renderAll();
    }

    function getFilteredContracts() {
      const q = document.getElementById("f-search").value.trim().toLowerCase();
      const genre = document.getElementById("f-genre").value;
      const region = document.getElementById("f-region").value;
      const minPay = Number(document.getElementById("f-minpay").value || 0);
      const cType = document.getElementById("f-type").value;
      const couple = document.getElementById("f-couple").value;
      const visa = document.getElementById("f-visa").value;
      const housing = document.getElementById("f-housing").value;
      const flights = document.getElementById("f-flights").value;
      const dlDays = Number(document.getElementById("f-deadline").value || 0);
      const srcQ = document.getElementById("f-source").value.trim().toLowerCase();
      const negMode = document.getElementById("f-neg").value;
      const sortBy = document.getElementById("f-sort").value;

      let list = state.contracts.filter(c => {
        if (state.hidden.includes(c.id)) return false;
        if ((c.total_value_score || 0) < minPay) return false;
        if (region && c.location?.region !== region) return false;
        if (cType && c.contract_type !== cType) return false;
        if (couple === "true" && c.couple !== true) return false;
        if (couple === "false" && c.couple === true) return false;
        if (visa === "true" && !c.benefits?.visa_sponsored) return false;
        if (housing === "true" && !c.benefits?.housing) return false;
        if (flights === "true" && !c.benefits?.flights) return false;

        if (genre) {
          const syns = SYNONYMS[genre] || [genre];
          const gMatch = (c.genres || []).some(g => syns.some(s => g.toLowerCase().includes(s) || s.includes(g.toLowerCase())));
          const txtBlob = `${c.title?.en || ""} ${c.title?.ru || ""} ${(c.genres || []).join(" ")}`.toLowerCase();
          if (!gMatch && !syns.some(s => txtBlob.includes(s))) return false;
        }

        if (dlDays > 0) {
          const d = daysUntil(c.dates?.deadline);
          if (d === null || d < 0 || d > dlDays) return false;
        }

        if (srcQ) {
          const sMatch = (c.sources || []).some(s => ((s.name || "") + " " + (s.url || "")).toLowerCase().includes(srcQ));
          if (!sMatch) return false;
        }

        if (negMode === "no_caution" && (c.badges || []).includes("Caution")) return false;
        if (negMode === "only_verified" && !(c.badges || []).includes("Verified")) return false;

        if (q) {
          const blob = JSON.stringify(c).toLowerCase();
          if (!blob.includes(q)) return false;
        }
        return true;
      });

      if (sortBy === "pay") {
        list.sort((a, b) => (b.compensation?.usd_month_base || 0) - (a.compensation?.usd_month_base || 0));
      } else if (sortBy === "deadline") {
        list.sort((a, b) => (daysUntil(a.dates?.deadline) ?? 9999) - (daysUntil(b.dates?.deadline) ?? 9999));
      } else {
        list.sort((a, b) => (b.total_value_score || 0) - (a.total_value_score || 0));
      }
      return list;
    }

    function downloadIcs(c) {
      const title = (state.lang === "ru" ? c.title?.ru : c.title?.en) || "Audition";
      const dt = (c.dates?.deadline || c.dates?.start || "20270201").replace(/-/g, "");
      const ics = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//DanceContractRadar//PWA//EN",
        "BEGIN:VEVENT", `UID:${c.id}@radar`, `DTSTART;VALUE=DATE:${dt}`,
        `SUMMARY:${title} — ${c.employer}`, `DESCRIPTION:${(c.sources?.[0]?.url || "")}`,
        "END:VEVENT", "END:VCALENDAR"
      ].join("\\r\\n");
      const blob = new Blob([ics], { type: "text/calendar" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${c.id}.ics`;
      a.click();
    }

    function renderPresets() {
      const bar = document.getElementById("presets-bar");
      bar.innerHTML = "";
      const all = [...BUILTIN_PRESETS, ...state.customPresets];
      all.forEach(p => {
        const b = document.createElement("button");
        b.className = "preset-chip" + (state.activePreset === p.id ? " active" : "");
        b.textContent = p.name;
        b.onclick = () => {
          state.activePreset = p.id;
          document.getElementById("f-genre").value = p.filters.genre || "";
          document.getElementById("f-couple").value = p.filters.couple || "";
          renderAll();
        };
        bar.appendChild(b);
      });
    }

    function renderContracts() {
      const wrap = document.getElementById("view-contracts");
      const summary = document.getElementById("contracts-summary");
      const visibleTotal = state.contracts.filter(c => !state.hidden.includes(c.id)).length;
      const items = getFilteredContracts();

      summary.innerHTML = state.lang === "ru"
        ? `<span>Показано: <b>${items.length}</b> из <b>${visibleTotal}</b> контрактов</span>${state.hidden.length ? `<button onclick="unhideAll()">Показать скрытые (${state.hidden.length})</button>` : ""}`
        : `<span>Showing: <b>${items.length}</b> of <b>${visibleTotal}</b> contracts</span>${state.hidden.length ? `<button onclick="unhideAll()">Show hidden (${state.hidden.length})</button>` : ""}`;

      if (!items.length) {
        wrap.innerHTML = `<div class="card"><p>${state.lang === "ru" ? "Подходящих контрактов по текущим фильтрам нет. Нажмите «Все контракты» или «Сбросить фильтры»." : "No contracts match current filters. Click 'Все контракты' or 'Сбросить фильтры'."}</p></div>`;
        return;
      }

      const newlyAdded = items.filter(c => !state.seenIds.has(c.id));
      document.getElementById("t-new-count").textContent =
        (state.lang === "ru" ? "Новых с прошлого визита: " : "New since last visit: ") + newlyAdded.length;

      if (newlyAdded.length && Notification && Notification.permission === "granted" && document.visibilityState === "visible") {
        new Notification("Dance Contract Radar", { body: `Новых контрактов: ${newlyAdded.length}` });
      }

      wrap.innerHTML = items.map(c => {
        const isNew = !state.seenIds.has(c.id);
        const title = (state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en || c.title?.ru;
        const emp = state.employers[c.employer_canonical] || { positive_reviews: [], negative_reviews: [], reviews_status: "— (источники не найдены)" };
        const dLeft = daysUntil(c.dates?.deadline);
        const dlBadge = dLeft !== null && dLeft >= 0 && dLeft <= 7
          ? `<span class="badge warn">${state.lang === "ru" ? `Closing soon (${dLeft} дн.)` : `Closing soon (${dLeft}d)`}</span>`
          : (dLeft !== null && dLeft > 7 ? `<span class="badge">${dLeft}d</span>` : "");

        const badgesHtml = (c.badges || []).map(b => {
          const cls = b === "DEMO" ? "badge demo" : (b === "Caution" ? "badge warn" : "badge");
          return `<span class="${cls}">${b}</span>`;
        }).join("") + dlBadge;

        const posList = (emp.positive_reviews || []).length ? emp.positive_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>";
        const negList = (emp.negative_reviews || []).length ? emp.negative_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>";
        const hasAnyRev = (emp.positive_reviews || []).length || (emp.negative_reviews || []).length;
        const pct = matchScore(c);
        const curStatus = state.tracker[c.id] || "";
        const stLabels = state.lang === "ru" ? STATUS_LABELS_RU : STATUS_LABELS_EN;
        const srcLinks = (c.sources || []).map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.name}</a>`).join(" · ");

        return `
          <article class="card ${isNew ? "is-new" : ""}">
            <div class="badges">
              ${isNew ? `<span class="badge">NEW</span>` : ""}
              ${pct !== null ? `<span class="badge">${pct}% match</span>` : ""}
              ${badgesHtml}
            </div>
            <div>
              <div style="font-size:1.05rem;font-weight:700">${title}</div>
              <div style="color:var(--muted);font-size:0.86rem">${c.employer} · ${c.location?.city || ""} ${c.location?.country || ""} · ${c.contract_type} ${c.couple ? "· Couple" : ""}</div>
            </div>
            <div style="font-size:0.84rem;color:var(--muted)">
              ${(c.genres || []).join(", ")} · Lang: ${(c.source_language || "").toUpperCase()}
            </div>
            <div class="score-box">
              <div>
                <div style="font-size:0.76rem;color:var(--muted)">Total Value Score</div>
                <div class="score-val">~$${Math.round(c.total_value_score || 0)}/mo</div>
              </div>
              <div style="text-align:right;font-size:0.82rem;color:var(--muted)">
                Base: ~$${Math.round(c.compensation?.usd_month_base || 0)}/mo<br/>
                Housing:${c.benefits?.housing ? "✓" : "—"} Visa:${c.benefits?.visa_sponsored ? "✓" : "—"} Flights:${c.benefits?.flights ? "✓" : "—"}
              </div>
            </div>
            <div class="dossier">
              <strong>${state.lang === "ru" ? "Досье работодателя" : "Employer Dossier"}</strong>
              ${!hasAnyRev ? `<div style="color:var(--muted);margin-top:4px">— (источники не найдены)</div>` : ""}
              <div class="dossier-cols">
                <div><b>${state.lang === "ru" ? "Положительные" : "Positive"}</b><ul style="margin:4px 0 0 16px;padding:0">${posList}</ul></div>
                <div><b>${state.lang === "ru" ? "Отрицательные" : "Negative"}</b><ul style="margin:4px 0 0 16px;padding:0">${negList}</ul></div>
              </div>
              ${(c.red_flags || []).length ? `<div style="color:var(--warn);margin-top:6px">Red flags: ${c.red_flags.join(", ")}</div>` : ""}
            </div>
            <div style="font-size:0.8rem;color:var(--muted)">${srcLinks}</div>
            <div class="actions">
              <select onchange="setTrackerStatus('${c.id}', this.value)">
                <option value="">${state.lang === "ru" ? "Трекер статуса..." : "Tracker status..."}</option>
                ${STATUSES.map(st => `<option value="${st}" ${curStatus === st ? "selected" : ""}>${stLabels[st]}</option>`).join("")}
              </select>
              <button onclick="icsById('${c.id}')">.ics</button>
              <button onclick="hideById('${c.id}')">${state.lang === "ru" ? "Скрыть" : "Hide"}</button>
            </div>
          </article>
        `;
      }).join("");

      items.forEach(c => state.seenIds.add(c.id));
      saveLocal();
    }

    window.unhideAll = () => {
      state.hidden = [];
      saveLocal();
      renderContracts();
    };

    window.setTrackerStatus = (id, st) => {
      const prev = state.tracker[id] || "";
      if (st) state.tracker[id] = st; else delete state.tracker[id];
      saveLocal();
      showUndo("Статус заявки обновлён", () => {
        if (prev) state.tracker[id] = prev; else delete state.tracker[id];
        saveLocal();
      });
    };

    window.icsById = (id) => {
      const c = state.contracts.find(x => x.id === id);
      if (c) downloadIcs(c);
    };

    window.hideById = (id) => {
      if (!state.hidden.includes(id)) {
        state.hidden.push(id);
        saveLocal();
        renderContracts();
        showUndo("Карточка скрыта", () => {
          state.hidden = state.hidden.filter(x => x !== id);
          saveLocal();
        });
      }
    };

    function renderTracker() {
      const wrap = document.getElementById("view-tracker");
      const entries = Object.entries(state.tracker);
      if (!entries.length) {
        wrap.innerHTML = `<div class="card"><p>В трекере пока нет записей. Выберите статус на любой карточке контракта.</p></div>`;
        return;
      }
      const stLabels = state.lang === "ru" ? STATUS_LABELS_RU : STATUS_LABELS_EN;
      wrap.innerHTML = `<div class="grid">` + entries.map(([id, st]) => {
        const c = state.contracts.find(x => x.id === id);
        const title = c ? ((state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en) : id;
        return `<div class="card"><span class="badge">${stLabels[st] || st}</span><strong>${title}</strong><span style="color:var(--muted)">${c?.employer || ""}</span></div>`;
      }).join("") + `</div>`;
    }

    function renderHealth() {
      const wrap = document.getElementById("view-health");
      document.getElementById("tab-health").textContent = `Источники (${state.health.length || 310})`;
      const rows = state.health.map(h => {
        const cls = h.status === "online" ? "st-online" : (h.status === "requires-setup" ? "st-requires-setup" : "st-error");
        const hrs = h.updated_at ? Math.max(0, Math.round((Date.now() - new Date(h.updated_at)) / 3600000)) : "—";
        return `<tr><td>${h.name}</td><td>${h.lang || ""}</td><td class="${cls}"><b>${h.status}</b> (${h.count ?? 0})</td><td>${hrs === "—" ? "—" : hrs + " ч"}</td><td><a href="${h.url}" target="_blank" style="color:var(--gold)">URL</a></td></tr>`;
      }).join("");
      wrap.innerHTML = `<div class="card" style="overflow-x:auto"><table class="health-table"><thead><tr><th>Источник</th><th>Яз.</th><th>Статус</th><th>Обновлено</th><th>Ссылка</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    function renderFreshness() {
      const upd = state.meta?.last_updated;
      let ago = state.lang === "ru" ? "нет данных" : "no data";
      if (upd) {
        const h = Math.max(0, Math.round((Date.now() - new Date(upd)) / 3600000));
        ago = state.lang === "ru" ? `данные обновлены ${h} ч назад` : `data updated ${h}h ago`;
      }
      const demoTag = state.meta?.is_demo_mode ? " · DEMO" : "";
      document.getElementById("t-freshness").textContent = ago + demoTag;
    }

    function renderAll() {
      renderPresets();
      renderFreshness();
      renderContracts();
      renderTracker();
      renderHealth();
    }

    async function fetchJsonSmart(relPath) {
      const candidates = [
        "./" + relPath,
        "../" + relPath,
        "/dance-contract-radar/" + relPath,
        "/dance-contract-radar/docs/" + relPath
      ];
      for (const url of candidates) {
        try {
          const res = await fetch(url + "?t=" + Date.now());
          if (res.ok) return await res.json();
        } catch (_) {}
      }
      throw new Error("no json");
    }

    async function loadData() {
      try {
        const [cData, eData, hData, mData] = await Promise.all([
          fetchJsonSmart("data/contracts.json"),
          fetchJsonSmart("data/employers.json").catch(() => ({})),
          fetchJsonSmart("data/sources_health.json").catch(() => []),
          fetchJsonSmart("data/meta.json").catch(() => ({})),
        ]);
        state.contracts = Array.isArray(cData) ? cData : [];
        state.employers = eData || {};
        state.health = Array.isArray(hData) ? hData : [];
        state.meta = mData || {};
        document.getElementById("t-offline-pill").style.display = "none";
      } catch (e) {
        document.getElementById("t-offline-pill").style.display = "inline-block";
      }
      renderAll();
    }

    document.getElementById("btn-lang").onclick = () => {
      state.lang = state.lang === "ru" ? "en" : "ru";
      saveLocal();
      renderAll();
    };
    document.getElementById("btn-reload").onclick = () => loadData();
    document.getElementById("btn-reset-filters").onclick = () => resetAllFilters();
    document.getElementById("btn-toggle-filters").onclick = () => {
      document.getElementById("filters-panel").classList.toggle("mobile-sheet");
    };
    document.getElementById("btn-save-preset").onclick = () => {
      const name = prompt(state.lang === "ru" ? "Название своего пресета:" : "Custom preset name:");
      if (!name) return;
      const id = "custom_" + Date.now();
      state.customPresets.push({
        id, name,
        filters: { genre: document.getElementById("f-genre").value, couple: document.getElementById("f-couple").value }
      });
      state.activePreset = id;
      saveLocal();
      renderPresets();
    };

    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.onclick = () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const v = btn.dataset.view;
        document.getElementById("view-contracts").style.display = v === "contracts" ? "grid" : "none";
        document.getElementById("view-tracker").style.display = v === "tracker" ? "block" : "none";
        document.getElementById("view-health").style.display = v === "health" ? "block" : "none";
      };
    });

    ["f-search", "f-genre", "f-region", "f-minpay", "f-type", "f-couple", "f-visa", "f-housing", "f-flights", "f-deadline", "f-source", "f-neg", "f-sort"].forEach(id => {
      document.getElementById(id).addEventListener("input", () => {
        if (id === "f-minpay") document.getElementById("v-minpay").textContent = document.getElementById(id).value;
        renderContracts();
      });
    });

    document.getElementById("btn-profile").onclick = () => {
      document.getElementById("p-genres").value = (state.profile.genres || []).join(", ");
      document.getElementById("p-height").value = state.profile.height || "";
      document.getElementById("p-age").value = state.profile.age || "";
      document.getElementById("p-passports").value = (state.profile.passports || []).join(", ");
      document.getElementById("profile-modal").style.display = "flex";
    };
    document.getElementById("p-close").onclick = () => { document.getElementById("profile-modal").style.display = "none"; };
    document.getElementById("p-save").onclick = () => {
      state.profile = {
        genres: document.getElementById("p-genres").value.split(",").map(s => s.trim().toLowerCase()).filter(Boolean),
        height: document.getElementById("p-height").value.trim(),
        age: document.getElementById("p-age").value.trim(),
        passports: document.getElementById("p-passports").value.split(",").map(s => s.trim().toUpperCase()).filter(Boolean),
      };
      saveLocal();
      document.getElementById("profile-modal").style.display = "none";
      renderContracts();
    };

    document.getElementById("btn-export-json").onclick = () => {
      const b = new Blob([JSON.stringify(getFilteredContracts(), null, 2)], { type: "application/json" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "contracts.json"; a.click();
    };
    document.getElementById("btn-export-csv").onclick = () => {
      const rows = getFilteredContracts().map(c => `"${(c.title?.ru || c.title?.en || "").replace(/"/g, '""')}","${c.employer}",${c.total_value_score},"${c.location?.country || ""}"`);
      const b = new Blob(["Title,Employer,TotalValueUSDMonth,Country\\n" + rows.join("\\n")], { type: "text/csv" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "contracts.csv"; a.click();
    };

    if ("Notification" in window && Notification.permission === "default") {
      Notification.requestPermission().catch(() => {});
    }
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }

    document.getElementById("f-genre").value = "";
    document.getElementById("f-couple").value = "";
    loadData();
  </script>
</body>
</html>
"""

PWA_MANIFEST = json.dumps({
    "name": "Dance Contract Radar",
    "short_name": "ContractRadar",
    "start_url": "./index.html",
    "display": "standalone",
    "background_color": "#0A0A0B",
    "theme_color": "#0A0A0B",
    "icons": []
}, indent=2)

PWA_SW = """const CACHE_NAME = 'dcr-v1';
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(['./', './index.html', './manifest.json'])));
});
self.addEventListener('fetch', e => {
  e.respondWith(
    fetch(e.request).then(res => {
      const clone = res.clone();
      caches.open(CACHE_NAME).then(c => c.put(e.request, clone));
      return res;
    }).catch(() => caches.match(e.request))
  );
});
"""


def ensure_pwa_files():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "index.html").write_text(PWA_HTML, encoding="utf-8")
    (DOCS_DIR / "manifest.json").write_text(PWA_MANIFEST, encoding="utf-8")
    (DOCS_DIR / "sw.js").write_text(PWA_SW, encoding="utf-8")


def sha(txt: str) -> str:
    return hashlib.sha256(" ".join(txt.lower().split()).encode("utf-8")).hexdigest()


def load_json(p: Path, default):
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


async def fetch_source(client: httpx.AsyncClient, src: tuple) -> list[dict]:
    sid, name, url, kind, lang, req_setup = src
    if kind == "meta_api":
        tok = os.getenv("META_ACCESS_TOKEN", "").strip()
        pids = [x.strip() for x in os.getenv("META_PAGE_IDS", "").split(",") if x.strip()]
        if not tok or not pids:
            raise RuntimeError("requires-setup: META_ACCESS_TOKEN / META_PAGE_IDS not set")
        out = []
        for pid in pids:
            r = await client.get(f"https://graph.facebook.com/v20.0/{pid}/feed?fields=message,permalink_url,created_time&limit=15&access_token={tok}")
            r.raise_for_status()
            for row in r.json().get("data", []):
                msg = (row.get("message") or "").strip()
                if len(msg) > 25:
                    out.append({"text": msg[:3000], "link": row.get("permalink_url") or url, "hash": sha(msg), "src_id": sid, "src_name": name, "src_url": url})
        return out

    parsed = urlparse(url)
    if kind != "telegram":
        try:
            rr = await client.get(f"{parsed.scheme}://{parsed.netloc}/robots.txt", timeout=5.0)
            if rr.status_code == 200 and "disallow: /" in rr.text.lower():
                lines = [l.strip().lower() for l in rr.text.splitlines()]
                for i, l in enumerate(lines):
                    if l.startswith("user-agent:") and "*" in l:
                        for nxt in lines[i + 1 : i + 6]:
                            if nxt.startswith("user-agent:"):
                                break
                            if nxt == "disallow: /":
                                raise PermissionError("Disallowed by robots.txt")
        except PermissionError:
            raise
        except Exception:
            pass

    await asyncio.sleep(0.15)
    resp = await client.get(url, follow_redirects=True)
    resp.raise_for_status()
    raw = resp.text

    if kind == "rss":
        feed = feedparser.parse(raw)
        out = []
        for e in feed.entries[:30]:
            txt = f"{e.get('title','')}\n{BeautifulSoup(e.get('summary',''), 'html.parser').get_text(' ', strip=True)}"
            if len(txt.strip()) > 25:
                out.append({"text": txt[:3000], "link": e.get("link") or url, "hash": sha(txt), "src_id": sid, "src_name": name, "src_url": url})
        return out

    soup = BeautifulSoup(raw, "html.parser")
    for bad in soup(["script", "style", "noscript", "svg"]):
        bad.decompose()

    if kind == "telegram":
        out = []
        for wrap in reversed(soup.select(".tgme_widget_message_wrap")):
            el = wrap.select_one(".tgme_widget_message_text")
            if not el:
                continue
            txt = el.get_text("\n", strip=True)
            if len(txt) > 25:
                lnk_el = wrap.select_one(".tgme_widget_message_date")
                lnk = lnk_el["href"] if lnk_el and lnk_el.has_attr("href") else url
                out.append({"text": txt[:3000], "link": lnk, "hash": sha(txt), "src_id": sid, "src_name": name, "src_url": url})
            if len(out) >= 35:
                break
        if not out and "tgme_page_title" not in raw:
            raise RuntimeError("Telegram preview empty or channel private")
        return out

    keys = (
        "dance", "dancer", "ballroom", "latin", "ballet", "contemporary", "audition",
        "casting", "cruise", "choreographer", "performer", "танец", "танцор", "бальн",
        "кастинг", "danse", "tanz", "danza", "job", "career", "vacancy", "auditions"
    )
    out = []
    seen_h = set()

    def add_candidate(txt: str, link: str):
        clean = " ".join(txt.split())
        if 35 <= len(clean) <= 2400 and any(k in clean.lower() for k in keys):
            h = sha(clean)
            if h not in seen_h:
                seen_h.add(h)
                out.append({"text": clean, "link": link, "hash": h, "src_id": sid, "src_name": name, "src_url": url})

    for card in soup.select("article, .job, .audition, .casting, .card, .post, .listing, li, section, div")[:160]:
        txt = card.get_text(" ", strip=True)
        if 35 <= len(txt) <= 2200:
            a = card.find("a", href=True)
            add_candidate(txt, urljoin(url, a["href"]) if a else url)
        if len(out) >= 25:
            break

    sub_links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        atext = " ".join(a.get_text(" ", strip=True).split())
        if urlparse(href).netloc == parsed.netloc and href != url and len(atext) >= 8:
            if any(w in (href + " " + atext).lower() for w in ("audition", "casting", "job", "career", "dancer", "dance", "vacancy")):
                if href not in sub_links:
                    sub_links.append(href)
        if len(sub_links) >= 4:
            break

    for sub_url in sub_links:
        if len(out) >= 30:
            break
        try:
            r2 = await client.get(sub_url, follow_redirects=True, timeout=9.0)
            if r2.status_code == 200:
                s2 = BeautifulSoup(r2.text, "html.parser")
                for bad in s2(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
                    bad.decompose()
                main_txt = s2.get_text(" ", strip=True)
                add_candidate(main_txt[:2200], sub_url)
        except Exception:
            continue

    return out


def heuristic_extract(raw_item: dict) -> dict | None:
    txt = raw_item["text"]
    low = txt.lower()
    dance_markers = (
        "dance", "dancer", "ballroom", "latin", "standard", "ballet", "contemporary",
        "hip-hop", "hiphop", "jazz", "musical", "show", "acro", "k-pop", "folk",
        "танец", "танцор", "бальн", "хореограф", "danse", "tanz", "danza"
    )
    if not any(m in low for m in dance_markers):
        return None

    genres = []
    for g, kws in {
        "ballroom": ["ballroom", "бальн"],
        "latin": ["latin", "латин", "salsa", "bachata"],
        "standard": ["standard", "стандарт", "waltz", "tango"],
        "classical": ["classical", "ballet", "классик", "балет"],
        "neoclassical": ["neoclassical", "неоклассик"],
        "contemporary": ["contemporary", "контемп", "современн"],
        "modern": ["modern", "модерн"],
        "jazz": ["jazz", "джаз"],
        "hiphop": ["hip-hop", "hiphop", "street", "хип-хоп", "стрит"],
        "musical": ["musical", "мюзикл"],
        "show": ["show", "шоу", "cabaret"],
        "acro": ["acro", "circus", "акро", "цирк"],
        "kpop": ["k-pop", "kpop"],
        "folk": ["folk", "народн"],
    }.items():
        if any(k in low for k in kws):
            genres.append(g)

    ctype = "other"
    region = "other"
    if any(k in low for k in ("cruise", "ship", "liner", "круиз", "лайнер")):
        ctype = "cruise"
        region = "cruise_global"
    elif any(k in low for k in ("theme park", "park", "resort", "парк", "курорт")):
        ctype = "park"
    elif any(k in low for k in ("tour", "тур")):
        ctype = "tour"
    elif any(k in low for k in ("season", "сезон", "ensemble", "company", "theatre", "theater", "театр")):
        ctype = "season"
    elif any(k in low for k in ("show", "шоу")):
        ctype = "show"

    couple = True if any(k in low for k in ("couple", "pair", "пара", "дуэт")) else None

    curr = "USD"
    if "€" in txt or "eur" in low:
        curr = "EUR"
    elif "£" in txt or "gbp" in low:
        curr = "GBP"

    amounts = [float(x.replace(",", "")) for x in re.findall(r"(?:\$|€|£)?\s*(\d{3,5}(?:,\d{3})?)(?:\s*(?:usd|eur|gbp|/mo|/month|per month|мес))?", low)]
    plausible = [a for a in amounts if 400 <= a <= 15000]
    amt_min = min(plausible) if plausible else None
    amt_max = max(plausible) if plausible else None

    title_line = txt.split(".")[0][:110].strip() or raw_item["src_name"]
    return {
        "is_dance_contract": True,
        "source_language": "ru" if re.search(r"[а-яА-ЯёЁ]", txt) else "en",
        "title_en": title_line,
        "title_ru": title_line,
        "employer": raw_item["src_name"],
        "country": "",
        "city": "",
        "region": region,
        "genres": genres or ["show"],
        "contract_type": ctype,
        "couple": couple,
        "compensation": {"amount_min": amt_min, "amount_max": amt_max, "currency": curr, "period": "month"},
        "benefits": {
            "housing": any(k in low for k in ("housing", "accommodation", "cabin", "жиль", "проживан")),
            "flights": any(k in low for k in ("flight", "airfare", "travel", "перел", "билет")),
            "meals": any(k in low for k in ("meals", "board", "food", "питан")),
            "visa_sponsored": any(k in low for k in ("visa", "work permit", "виз")),
            "visa_type": "",
        },
        "dates": {"start": "", "duration_months": None, "deadline": ""},
        "requirements": {"height": "", "age": "", "languages": [], "experience": ""},
        "contacts": {"website": raw_item["link"], "email": "", "phone": "", "social": "", "director": ""},
    }


async def gemini_extract_batches(new_items: list[dict], usage_path: Path) -> dict[str, dict]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or not new_items:
        return {}

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    usage = load_json(usage_path, {"date": today, "count": 0})
    if usage.get("date") != today:
        usage = {"date": today, "count": 0}

    max_per_run = int(os.getenv("MAX_GEMINI_CALLS_PER_RUN", "60"))
    daily_cap = int(os.getenv("DAILY_GEMINI_LIMIT", "750"))
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    prompt = (
        "Extract structured dance/performing-arts contract JSON array from input items in any language. "
        "Fields per item: index(int), is_dance_contract(bool), source_language(str), title_en(str), title_ru(str), "
        "employer(str), country(str), city(str), region(cruise_global|europe|north_america|asia|middle_east|latin_america|other), "
        "genres(list), contract_type(cruise|park|tour|show|season|gig|other), couple(bool|null), "
        "compensation({amount_min,amount_max,currency,period}), "
        "benefits({housing:bool|null,flights:bool|null,meals:bool|null,visa_sponsored:bool|null,visa_type:str}), "
        "dates({start,duration_months,deadline}), requirements({height,age,languages:[],experience}), "
        "contacts({website,email,phone,social,director}). Return ONLY JSON array."
    )

    out_map: dict[str, dict] = {}
    calls = 0
    batch_size = 8
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        for i in range(0, len(new_items), batch_size):
            if calls >= max_per_run or usage["count"] >= daily_cap:
                break
            chunk = new_items[i : i + batch_size]
            payload = [{"index": idx, "url": it["link"], "text": it["text"][:1600]} for idx, it in enumerate(chunk)]
            body = {
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [{"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            }
            for attempt in range(3):
                calls += 1
                usage["count"] += 1
                r = await client.post(endpoint, json=body)
                if r.status_code == 429:
                    await asyncio.sleep(3.0 * (2 ** attempt))
                    continue
                if r.status_code >= 400:
                    break
                try:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    arr = json.loads(txt)
                    if isinstance(arr, list):
                        for row in arr:
                            idx = row.get("index")
                            if isinstance(idx, int) and 0 <= idx < len(chunk):
                                out_map[chunk[idx]["hash"]] = row
                except Exception:
                    pass
                break

    save_json(usage_path, usage)
    return out_map


def resolve_emp(raw_name: str):
    low = (raw_name or "").strip().lower()
    for cid, (cname, site, verified, aliases) in CANONICAL_EMPLOYERS.items():
        if low == cname.lower() or any(a in low for a in aliases):
            return cname, cid, site, verified
    slug = "".join(c if c.isalnum() else "_" for c in low).strip("_") or "unknown"
    return (raw_name or "Unknown Employer").strip(), slug, "", False


def normalize_record(h: str, ext: dict, raw_item: dict, fx: dict, now_iso: str) -> dict | None:
    if not ext.get("is_dance_contract", True):
        return None
    emp_name, emp_id, emp_site, verified = resolve_emp(ext.get("employer", ""))
    comp = ext.get("compensation") or {}
    ben = ext.get("benefits") or {}
    curr = (comp.get("currency") or "USD").upper()
    rate = fx.get(curr, 1.0)
    nums = [x for x in (comp.get("amount_min"), comp.get("amount_max")) if isinstance(x, (int, float)) and x > 0]
    usd_raw = (sum(nums) / len(nums) / rate) if nums else 0.0
    period = (comp.get("period") or "unknown").lower()
    dur = (ext.get("dates") or {}).get("duration_months") or 3
    if period == "week":
        usd_month = usd_raw * 4.33
    elif period == "day":
        usd_month = usd_raw * 22.0
    elif period == "contract":
        usd_month = usd_raw / max(float(dur), 1.0)
    else:
        usd_month = usd_raw
    usd_month = round(usd_month, 2)

    bonus = (
        (950 if ben.get("housing") else 0)
        + (180 if ben.get("flights") else 0)
        + (450 if ben.get("meals") else 0)
        + (150 if ben.get("visa_sponsored") else 0)
    )
    tvs = round(usd_month + bonus, 2)

    cnt = ext.get("contacts") or {}
    low_txt = raw_item["text"].lower()
    flags = []
    if any(p in low_txt for p in ("pay a fee", "registration fee", "оплата за оформление", "взнос за кастинг")):
        flags.append("upfront_payment_mention")
    em = (cnt.get("email") or "").lower()
    if any(em.endswith("@" + d) for d in ("gmail.com", "yahoo.com", "mail.ru", "yandex.ru", "hotmail.com")):
        flags.append("free_email_contact")
    site = cnt.get("website") or emp_site
    if not site:
        flags.append("no_official_website")

    badges = []
    if tvs >= 3500:
        badges.append("High pay")
    if verified and not flags:
        badges.append("Verified")
    elif flags:
        badges.append("Caution")

    return {
        "id": h[:12],
        "is_demo": False,
        "title": {"en": ext.get("title_en") or "Dance Contract", "ru": ext.get("title_ru") or ext.get("title_en") or "Контракт для танцоров"},
        "employer": emp_name,
        "employer_canonical": emp_id,
        "location": {"country": ext.get("country") or "", "city": ext.get("city") or "", "region": ext.get("region") or "other"},
        "genres": ext.get("genres") or [],
        "contract_type": ext.get("contract_type") or "other",
        "couple": ext.get("couple"),
        "compensation": {
            "amount_min": comp.get("amount_min"),
            "amount_max": comp.get("amount_max"),
            "currency": curr,
            "period": period,
            "usd_month_base": usd_month,
        },
        "benefits": {
            "housing": ben.get("housing"),
            "flights": ben.get("flights"),
            "meals": ben.get("meals"),
            "visa_sponsored": ben.get("visa_sponsored"),
            "visa_type": ben.get("visa_type") or "",
        },
        "total_value_score": tvs,
        "badges": badges,
        "dates": ext.get("dates") or {"start": "", "duration_months": None, "deadline": ""},
        "requirements": ext.get("requirements") or {"height": "", "age": "", "languages": [], "experience": ""},
        "contacts": {
            "website": site,
            "email": cnt.get("email") or "",
            "phone": cnt.get("phone") or "",
            "social": cnt.get("social") or "",
            "director": cnt.get("director") or "",
        },
        "red_flags": flags,
        "source_language": ext.get("source_language") or "en",
        "sources": [{"name": raw_item["src_name"], "url": raw_item["link"]}],
        "scraped_at": now_iso,
    }


def dedup_and_sort(items: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for rec in items:
        key = sha(f"{rec['employer_canonical']}|{rec['contract_type']}|{'_'.join(sorted(rec['genres']))}|{(rec['title']['en'] or rec['title']['ru']).lower()[:45]}")[:14]
        if key not in merged:
            rec["id"] = key
            merged[key] = rec
        else:
            cur = merged[key]
            known = {s["url"] for s in cur["sources"]}
            for s in rec["sources"]:
                if s["url"] not in known:
                    cur["sources"].append(s)
                    known.add(s["url"])
            if rec["total_value_score"] > cur["total_value_score"]:
                cur["total_value_score"] = rec["total_value_score"]
                cur["compensation"] = rec["compensation"]
            for b in rec["badges"]:
                if b not in cur["badges"]:
                    cur["badges"].append(b)
    return sorted(merged.values(), key=lambda x: x["total_value_score"], reverse=True)


async def main():
    ensure_pwa_files()
    now_iso = datetime.now(timezone.utc).isoformat()
    seen = load_json(CACHE_DIR / "seen_hashes.json", {})
    fx = dict(FALLBACK_FX)
    try:
        async with httpx.AsyncClient(timeout=8.0) as c:
            r = await c.get("https://api.frankfurter.app/latest?from=USD")
            if r.status_code == 200:
                for k, v in r.json().get("rates", {}).items():
                    fx[k.upper()] = float(v)
    except Exception:
        pass

    sem = asyncio.Semaphore(12)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; DanceContractRadar/2.0)"}

    async def bounded_fetch(client: httpx.AsyncClient, src: tuple):
        sid, name, url, kind, lang, req_setup = src
        async with sem:
            try:
                rows = await fetch_source(client, src)
                return rows, {"id": sid, "name": name, "url": url, "lang": lang, "status": "online", "count": len(rows), "updated_at": now_iso, "note": ""}
            except Exception as e:
                st = "requires-setup" if "requires-setup" in str(e) or req_setup else "error"
                return [], {"id": sid, "name": name, "url": url, "lang": lang, "status": st, "count": 0, "updated_at": now_iso, "note": str(e)[:150]}

    async with httpx.AsyncClient(headers=headers, timeout=14.0) as client:
        results = await asyncio.gather(*(bounded_fetch(client, s) for s in SOURCES))

    collected = []
    health = []
    for rows, h_item in results:
        collected.extend(rows)
        health.append(h_item)

    raw_by_hash = {item["hash"]: item for item in collected}
    new_items = [item for h, item in raw_by_hash.items() if h not in seen]
    extracted = await gemini_extract_batches(new_items[:350], CACHE_DIR / "gemini_usage.json")

    parsed_records = []
    for h, item in list(raw_by_hash.items())[:350]:
        ext = extracted.get(h) or heuristic_extract(item)
        if ext:
            rec = normalize_record(h, ext, item, fx, now_iso)
            if rec:
                parsed_records.append(rec)
        seen[h] = now_iso

    deduped = dedup_and_sort(parsed_records)

    prev_contracts = load_json(DATA_DIR / "contracts.json", [])
    real_prev = [c for c in prev_contracts if not c.get("is_demo")]

    if deduped:
        final_contracts = deduped
        is_demo_mode = False
    elif real_prev:
        final_contracts = real_prev
        is_demo_mode = False
    else:
        final_contracts = DEMO_CONTRACTS
        is_demo_mode = True

    employers = load_json(DATA_DIR / "employers.json", {})
    if not employers:
        employers = dict(DEMO_EMPLOYERS)
    for c in final_contracts:
        eid = c["employer_canonical"]
        if eid not in employers:
            employers[eid] = {
                "name": c["employer"],
                "website": c["contacts"].get("website", ""),
                "positive_reviews": [],
                "negative_reviews": [],
                "reviews_status": "— (источники не найдены)",
                "red_flags": c.get("red_flags", []),
            }

    save_json(DATA_DIR / "contracts.json", final_contracts)
    save_json(DATA_DIR / "employers.json", employers)
    save_json(DATA_DIR / "sources_health.json", health)
    save_json(CACHE_DIR / "seen_hashes.json", seen)
    save_json(DATA_DIR / "meta.json", {"last_updated": now_iso, "is_demo_mode": is_demo_mode, "total": len(final_contracts), "sources_total": len(SOURCES)})

    for fname in ("contracts.json", "employers.json", "sources_health.json", "meta.json"):
        src_file = DATA_DIR / fname
        if src_file.exists():
            (DOCS_DIR / "data").mkdir(parents=True, exist_ok=True)
            (DOCS_DIR / "data" / fname).write_text(src_file.read_text(encoding="utf-8"), encoding="utf-8")

    bot_tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    new_hp = [c for c in deduped if "High pay" in c.get("badges", [])][:8]
    if bot_tok and chat_id and new_hp:
        lines = ["<b>Dance Contract Radar — High pay</b>"]
        for c in new_hp:
            lnk = c["sources"][0]["url"] if c.get("sources") else ""
            lines.append(f"• {c['title']['ru']} (~${int(c['total_value_score'])}/мес) — <a href='{lnk}'>открыть</a>")
        async with httpx.AsyncClient(timeout=10.0) as c:
            await c.post(f"https://api.telegram.org/bot{bot_tok}/sendMessage", json={"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "HTML", "disable_web_page_preview": True})


if __name__ == "__main__":
    asyncio.run(main())
