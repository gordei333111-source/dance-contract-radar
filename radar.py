import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, urljoin, urlparse
from bs4 import BeautifulSoup
import feedparser
import httpx

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
DOCS_DIR = ROOT / "docs"

# (id, name, url, kind, lang, req_setup)
BASE_SOURCES = [
    ("primeline_urgent", "Prime Line Agency — Urgent Ballroom & Latin Couples", "https://www.primelineagency.com/jobs/urgent/ballroom-latin-couples-worldwide-2027", "web", "EN", False),
    ("primeline_jobs", "Prime Line Agency — Jobs", "https://www.primelineagency.com/jobs", "web", "EN", False),
    ("primeline_auditions", "Prime Line Agency — Auditions", "https://www.primelineagency.com/auditions", "web", "EN", False),
    ("rising_stars_jobs", "Rising Stars Talent Agency", "https://www.risingstars.com.ua/jobs.php", "web", "EN/RU", False),
    ("rising_stars_intl", "Rising Stars International", "https://risingstars-talents.com/dance-jobs-in-china/", "web", "EN", False),
    ("audition_dance_open", "Audition.Dance — Open Calls", "https://audition.dance/other-auditions", "web", "EN", False),
    ("audition_dance_ballet", "Audition.Dance — Ballet", "https://audition.dance/ballet-auditions", "web", "EN", False),
    ("audition_dance_contemp", "Audition.Dance — Contemporary", "https://audition.dance/contemporary-auditions", "web", "EN", False),
    ("ew_cruise_dancers", "Entertainers Worldwide — Cruise Dancers", "https://www.entertainersworldwidejobs.com/dancer-jobs/cruise-ship", "web", "EN", False),
    ("ew_ballroom_cruise", "Entertainers Worldwide — Ballroom Cruise", "https://www.entertainersworldwidejobs.com/ballroom-dancer-jobs/cruise-ship", "web", "EN", False),
    ("ew_dancer_jobs", "Entertainers Worldwide — Dancer Jobs", "https://www.entertainersworldwidejobs.com/dancer-jobs", "web", "EN", False),
    ("backstage_dance", "Backstage — Dance Auditions", "https://www.backstage.com/casting/open-casting-calls/dance-auditions/", "web", "EN", True),
    ("dance_opps_rss", "Dancing Opportunities (RSS)", "https://dancingopportunities.com/category/auditions/feed/", "rss", "EN", False),
    ("dance_opps_web", "Dancing Opportunities", "https://dancingopportunities.com/category/auditions/", "web", "EN", False),
    ("rccl_auditions", "Royal Caribbean Productions", "https://www.royalcaribbeanproductions.com/auditions/", "web", "EN", False),
    ("rccl_careers", "Royal Caribbean Careers", "https://www.royalcaribbean.com/careers/", "web", "EN", False),
    ("celebrity_ent", "Celebrity Cruises Entertainment", "https://www.celebritycruises.com/things-to-do-onboard/entertainment", "web", "EN", False),
    ("ncl_casting", "Norwegian Cruise Line Casting", "https://www.ncl.com/about/careers", "web", "EN", False),
    ("msc_careers", "MSC Cruises Careers", "https://www.careers.msccruises.com/go/Entertainment-Jobs/4462501/", "web", "EN/IT", False),
    ("disney_cruise", "Disney Cruise Line Auditions", "https://www.disneyauditions.com/", "web", "EN", False),
    ("princess_ent", "Princess Cruises Entertainment", "https://www.princesscruisesentertainment.com/auditions", "web", "EN", False),
    ("princess_careers", "Princess Cruises Careers", "https://www.princess.com/careers/", "web", "EN", False),
    ("hal_careers", "Holland America Line Careers", "https://www.hollandamerica.com/en/careers", "web", "EN", False),
    ("cunard_careers", "Cunard Careers", "https://www.cunard.com/en-gb/about-us/careers", "web", "EN", False),
    ("costa_careers", "Costa Crociere Careers", "https://www.costacrociere.it/lavora-con-noi.html", "web", "IT/EN", False),
    ("aida_careers", "AIDA Cruises Karriere", "https://www.aida.de/karriere", "web", "DE", False),
    ("tui_cruises", "TUI Cruises Karriere", "https://www.tuicruises.com/karriere", "web", "DE", False),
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
    ("stage_dance", "The Stage Jobs — Dance", "https://www.thestage.co.uk/jobs/dance/", "web", "EN", False),
    ("danceplug", "DancePlug Auditions", "https://www.danceplug.com/auditions", "web", "EN", False),
    ("mandy_dance", "Mandy — Dance Jobs", "https://www.mandy.com/aa/jobs/dance", "web", "EN", True),
    ("starnow_dance", "StarNow — Dancers", "https://www.starnow.com/casting-calls/dancers/", "web", "EN", True),
    ("casting_networks", "Casting Networks", "https://www.castingnetworks.com/casting-calls/", "web", "EN", True),
    ("au_ditions_web", "au-di-tions.com", "https://au-di-tions.com/", "web", "EN", False),
    ("dance_mag", "Dance Magazine Auditions", "https://www.dancemagazine.com/auditions/", "web", "EN", False),
    ("pointe_mag", "Pointe Magazine Auditions", "https://pointemagazine.com/auditions/", "web", "EN", False),
    ("dance_informa", "Dance Informa Auditions", "https://danceinforma.com/category/auditions/", "web", "EN", False),
    ("dance_europe", "Dance Europe Auditions", "https://danceeurope.net/auditions/", "web", "EN", False),
    ("mta_auditions", "MusicalTheatreAudition", "https://www.musicaltheatreaudition.com/", "web", "EN", False),
    ("broadwayworld", "BroadwayWorld Auditions", "https://www.broadwayworld.com/auditions/", "web", "EN", False),
    ("playbill_jobs", "Playbill Jobs & Auditions", "https://www.playbill.com/jobs", "web", "EN", False),
    ("spotlight_uk", "Spotlight UK", "https://www.spotlight.com/", "web", "EN", True),
    ("actors_access", "Actors Access", "https://actorsaccess.com/", "web", "EN", True),
    ("artshub_jobs", "ArtsHub Jobs", "https://www.artshub.co.uk/jobs/", "web", "EN", False),
    ("ausdance_jobs", "Ausdance Auditions", "https://ausdance.org.au/", "web", "EN", False),
    ("onedance_uk", "One Dance UK Jobs", "https://www.onedanceuk.org/jobs/", "web", "EN", False),
    ("tanznetz_rss", "Tanznetz Jobs (RSS)", "https://www.tanznetz.de/jobs", "rss", "DE", False),
    ("theapolis_de", "Theapolis Jobs", "https://www.theapolis.de/en/jobs", "web", "DE/EN", False),
    ("kulturmgmt_de", "Kulturmanagement Tanz", "https://www.kulturmanagement.net/", "web", "DE", False),
    ("cnd_france", "CND France Auditions", "https://www.cnd.fr/fr/page/103-auditions", "web", "FR", False),
    ("opera_paris", "Opéra National de Paris", "https://www.operadeparis.fr/en/auditions", "web", "FR/EN", False),
    ("danza_es", "Danza.es INAEM", "https://www.danza.es/actualidad/audiciones", "web", "ES", False),
    ("danca_pauta_rss", "Dança em Pauta (RSS)", "https://dancaempauta.com.br/", "rss", "PT", False),
    ("mixfame_gcc", "Mixfame GCC Casting", "https://www.mixfame.com/casting-calls", "web", "EN/AR", False),
    ("meta_fb_ig", "Meta Graph API (FB/IG)", "https://graph.facebook.com/v20.0/", "meta_api", "Multi", True),
    ("meta_ig_biz", "Meta Graph API IG Biz", "https://graph.facebook.com/v20.0/ig/", "meta_api", "Multi", True),
]

TELEGRAM_CHANNELS: list[tuple[str, str]] = [
    ("talentguideagency", "TG: Talent Guide Official"),
    ("au_di_tions", "TG: au-di-tions.com"),
]

TG_DISCOVERY_QUERIES = [
    "site:t.me dance auditions contracts",
    "site:t.me dancer jobs casting abroad",
    "site:t.me кастинг танцоров контракт",
    "site:t.me шоу балет вакансии танцы",
    "site:t.me cruise dancers entertainment jobs",
    "site:t.me ballroom latin dancers contracts",
    "site:t.me contemporary ballet auditions",
]

REAL_COMPANIES_AND_VENUES = [
    ("staatsballett_berlin", "Staatsballett Berlin", "https://www.staatsballett-berlin.de/en/ensemble/auditions", "web", "DE/EN"),
    ("bayerisches_ballett", "Bayerisches Staatsballett", "https://www.staatsoper.de/bayerisches-staatsballett/ensemble/vorsprechen", "web", "DE/EN"),
    ("wiener_ballett", "Wiener Staatsballett", "https://www.wiener-staatsballett.at/en/", "web", "DE/EN"),
    ("teatro_real_es", "Teatro Real Madrid", "https://www.teatroreal.es/", "web", "ES"),
    ("liceu_bcn", "Gran Teatre del Liceu", "https://www.liceubarcelona.cat/en", "web", "ES/CA/EN"),
    ("funarte_br", "Funarte Brasil", "https://www.gov.br/funarte/pt-br", "web", "PT"),
    ("la_scala_it", "Teatro alla Scala", "https://www.teatroallascala.org/en/", "web", "IT/EN"),
    ("ballet_jp", "Ballet JP Auditions", "https://www.ballet-jp.com/", "web", "JA"),
    ("nntt_tokyo", "New National Theatre Tokyo", "https://www.nntt.jac.go.jp/english/", "web", "JA/EN"),
    ("arko_kr", "Arts Council Korea", "https://www.arko.or.kr/", "web", "KO"),
    ("spac_kr", "Seoul Performing Arts", "https://www.spac.or.kr/", "web", "KO"),
    ("chinadance_zh", "China Dance", "https://www.chinadance.cn/", "web", "ZH"),
    ("hkapa_edu", "HKAPA Performing Arts", "https://www.hkapa.edu/", "web", "ZH/EN"),
    ("dubai_opera", "Dubai Opera", "https://www.dubaiopera.com/", "web", "EN/AR"),
    ("bolshoi_ru", "Большой театр", "https://bolshoi.ru/about/job/", "web", "RU"),
    ("mariinsky_ru", "Мариинский театр", "https://www.mariinsky.ru/", "web", "RU"),
    ("musicaltheatre_ru", "Театр мюзикла", "https://www.musicaltheatre.ru/", "web", "RU"),
    ("yubi_ru", "ДС Юбилейный Шоу", "https://yubi.ru/", "web", "RU"),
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


def load_extra_telegram_handles() -> list[tuple[str, str]]:
    """Подгружает дополнительные Telegram-хендлы из data/telegram_handles.json или TG_HANDLES_FILE."""
    extra: list[tuple[str, str]] = []
    custom_path = os.getenv("TG_HANDLES_FILE", "").strip()
    candidates = [Path(custom_path)] if custom_path else [DATA_DIR / "telegram_handles.json"]
    for p in candidates:
        if not p or not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for row in data:
                    if isinstance(row, str):
                        h = row.strip().lstrip("@")
                        if h:
                            extra.append((h, f"TG: @{h}"))
                    elif isinstance(row, dict):
                        h = str(row.get("handle") or row.get("username") or "").strip().lstrip("@")
                        title = str(row.get("name") or row.get("title") or f"TG: @{h}").strip()
                        if h:
                            extra.append((h, title))
        except Exception:
            pass
    return extra


async def discover_telegram_handles_from_web(client: httpx.AsyncClient) -> list[tuple[str, str]]:
    """Ищет кандидатов публичных Telegram-хендлов через веб-поиск и сохраняет кэш найденных адресов."""
    cache_file = CACHE_DIR / "discovered_tg_handles.json"
    found_map: dict[str, str] = {}
    cached = load_json(cache_file, [])
    if isinstance(cached, list):
        for item in cached:
            if isinstance(item, dict) and item.get("handle"):
                h = str(item["handle"]).strip().lstrip("@").lower()
                if re.fullmatch(r"[a-z0-9_]{4,32}", h) and h not in ("s", "share", "joinchat", "addstickers", "proxy"):
                    found_map[h] = str(item.get("name") or f"TG: @{h}")

    handle_re = re.compile(r"(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/(?:s/)?([a-zA-Z0-9_]{4,32})")
    for q in TG_DISCOVERY_QUERIES:
        try:
            r = await client.get(
                f"https://r.jina.ai/http://duckduckgo.com/html/?q={quote(q)}",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=10.0,
            )
            if r.status_code == 200 and len(r.text) > 100:
                for m in handle_re.finditer(r.text):
                    h = m.group(1).lower()
                    if h not in ("s", "share", "joinchat", "addstickers", "proxy") and h not in found_map:
                        found_map[h] = f"TG: @{h}"
        except Exception:
            continue

    discovered_list = [{"handle": h, "name": n} for h, n in sorted(found_map.items())]
    save_json(cache_file, discovered_list)
    return [(item["handle"], item["name"]) for item in discovered_list]


async def build_sources_async(client: httpx.AsyncClient) -> list[tuple]:
    items = list(BASE_SOURCES)
    seen_ids = {s[0] for s in items}
    seen_urls = {s[2].rstrip("/") for s in items}

    def add_src(sid: str, name: str, url: str, kind: str, lang: str, req_setup: bool = False):
        norm_u = url.rstrip("/")
        if sid not in seen_ids and norm_u not in seen_urls:
            seen_ids.add(sid)
            seen_urls.add(norm_u)
            items.append((sid, name, url, kind, lang, req_setup))

    discovered_tg = await discover_telegram_handles_from_web(client)
    all_tg = list(TELEGRAM_CHANNELS) + load_extra_telegram_handles() + discovered_tg
    for handle, title in all_tg:
        clean_h = handle.strip().lstrip("@").lower()
        if re.fullmatch(r"[a-z0-9_]{4,32}", clean_h):
            add_src(f"tg_{clean_h}", title, f"https://t.me/s/{clean_h}", "telegram", "RU/EN", False)

    for sid, name, url, kind, lang in REAL_COMPANIES_AND_VENUES:
        add_src(sid, name, url, kind, lang, False)

    return items


CANONICAL_EMPLOYERS = {
    "prime_line": ("Prime Line Agency", "https://www.primelineagency.com", True, ["prime line"]),
    "rising_stars": ("Rising Stars Talent Agency", "https://www.risingstars.com.ua", True, ["rising stars"]),
    "royal_caribbean": ("Royal Caribbean Productions", "https://www.royalcaribbeanproductions.com", True, ["royal caribbean", "rccl"]),
    "celebrity_cruises": ("Celebrity Cruises", "https://www.celebritycruises.com", True, ["celebrity cruises", "celebrity"]),
    "ncl": ("Norwegian Cruise Line", "https://www.ncl.com", True, ["norwegian cruise line", "ncl"]),
    "msc_cruises": ("MSC Cruises", "https://www.msccruises.com", True, ["msc cruises", "msc"]),
    "disney": ("Disney Live Entertainment", "https://jobs.disneycareers.com", True, ["disney", "disneyland", "tokyo disney"]),
    "universal": ("Universal Destinations", "https://www.universalorlando.com", True, ["universal", "usj"]),
    "cirque": ("Cirque du Soleil", "https://www.cirquedusoleil.com", True, ["cirque du soleil", "cirque"]),
    "rws": ("RWS Entertainment Group", "https://www.rwsglobal.com", True, ["rws"]),
}

VALID_GENRE_KEYS = {
    "ballroom", "latin", "standard", "classical", "neoclassical", "contemporary",
    "modern", "jazz", "hiphop", "musical", "show", "acro", "kpop", "folk"
}

GENRE_ALIASES = {
    "ballroom": ["ballroom", "бальн", "dancesport"],
    "latin": ["latin", "латин", "salsa", "bachata", "cha-cha", "chacha", "rumba", "samba"],
    "standard": ["standard", "стандарт", "waltz", "tango", "foxtrot", "quickstep"],
    "classical": ["classical", "ballet", "классик", "балет"],
    "neoclassical": ["neoclassical", "неоклассик"],
    "contemporary": ["contemporary", "contemp", "контемп", "современн"],
    "modern": ["modern", "модерн"],
    "jazz": ["jazz", "джаз"],
    "hiphop": ["hiphop", "hip-hop", "hip hop", "street", "хип-хоп", "стрит", "breakdance"],
    "musical": ["musical", "мюзикл", "theatre", "theater"],
    "show": ["show", "шоу", "cabaret", "dance", "танц", "ensemble", "cruise"],
    "acro": ["acro", "circus", "акро", "цирк", "aerial"],
    "kpop": ["kpop", "k-pop", "idol"],
    "folk": ["folk", "народн"],
}

FALLBACK_FX = {
    "USD": 1.0, "EUR": 0.92, "GBP": 0.79, "AED": 3.67, "SAR": 3.75,
    "JPY": 155.0, "KRW": 1400.0, "CNY": 7.25, "BRL": 5.80, "RUB": 95.0,
}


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


def sanitize_genres(raw_genres, fallback_text: str = "") -> list[str]:
    result = []
    if isinstance(raw_genres, list):
        for g in raw_genres:
            low = str(g or "").strip().lower()
            if not low:
                continue
            if low in VALID_GENRE_KEYS and low not in result:
                result.append(low)
                continue
            for key, aliases in GENRE_ALIASES.items():
                if any(a in low or low in a for a in aliases):
                    if key not in result:
                        result.append(key)
                    break

    low_txt = (fallback_text or "").lower()
    for key, aliases in GENRE_ALIASES.items():
        if key == "show":
            continue
        if any(a in low_txt for a in aliases) and key not in result:
            result.append(key)

    if not result:
        result.append("show")
    return result


def make_ru_fallback_title(title_line: str, ctype: str, genres: list[str]) -> str:
    if re.search(r"[а-яА-ЯёЁ]", title_line):
        return title_line
    type_ru = {
        "cruise": "Круизный контракт",
        "park": "Контракт в парке развлечений",
        "tour": "Гастрольный контракт",
        "show": "Шоу-контракт",
        "season": "Сезонный контракт",
        "gig": "Разовый контракт",
    }.get(ctype, "Танцевальный контракт")
    genre_ru = {
        "ballroom": "Бальные танцы",
        "latin": "Латина",
        "standard": "Стандарт",
        "classical": "Классика / Балет",
        "neoclassical": "Неоклассика",
        "contemporary": "Контемп",
        "modern": "Модерн",
        "jazz": "Джаз",
        "hiphop": "Хип-хоп / Стрит",
        "musical": "Мюзикл",
        "show": "Шоу",
        "acro": "Акробатика / Цирк",
        "kpop": "K-pop",
        "folk": "Народные",
    }.get(genres[0] if genres else "show", "Танцы")
    clean_short = re.sub(r"\s+", " ", title_line).strip()[:75]
    return f"{type_ru} ({genre_ru}): {clean_short}" if clean_short else f"{type_ru} — {genre_ru}"


def is_junk_page_text(low: str) -> bool:
    return any(m in low for m in (
        "cookie policy", "privacy policy", "accept all cookies", "search results",
        "no matching jobs", "sign in to continue", "create an account to view", "enable javascript",
        "download telegram", "view in telegram", "open in telegram"
    ))


def is_expired_text(low: str) -> bool:
    return any(m in low for m in ("closed audition", "audition closed", "positions filled", "casting closed"))


def parse_telegram_html(raw: str, sid: str, name: str, url: str) -> tuple[list[dict], bool]:
    soup = BeautifulSoup(raw, "html.parser")
    has_channel_header = bool(soup.select_one(".tgme_channel_info, .tgme_page_title"))
    wraps = list(reversed(soup.select(".tgme_widget_message_wrap")))
    is_live = has_channel_header or len(wraps) > 0
    out = []
    for wrap in wraps:
        el = wrap.select_one(".tgme_widget_message_text")
        if not el:
            continue
        txt = el.get_text("\n", strip=True)
        low = txt.lower()
        if len(txt) > 30 and not is_expired_text(low) and not is_junk_page_text(low):
            lnk_el = wrap.select_one(".tgme_widget_message_date")
            link = lnk_el["href"] if lnk_el and lnk_el.has_attr("href") else url
            out.append({"text": txt[:3000], "link": link, "hash": sha(txt), "src_id": sid, "src_name": name, "src_url": url})
        if len(out) >= 40:
            break
    return out, is_live


async def fetch_via_mirror(client: httpx.AsyncClient, url: str, ua: str) -> str:
    clean_u = url.replace("https://", "").replace("http://", "")
    r = await client.get(f"https://r.jina.ai/http://{clean_u}", headers={"User-Agent": ua}, timeout=12.0)
    if r.status_code == 200 and len(r.text) > 120:
        return r.text
    return ""


async def fetch_source(client: httpx.AsyncClient, src: tuple) -> tuple[list[dict], bool]:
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
        return out, True

    if req_setup:
        raise RuntimeError(f"requires-setup: {name}")

    parsed = urlparse(url)
    await asyncio.sleep(0.06)
    extra_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
        "Referer": "https://t.me/" if kind == "telegram" else f"{parsed.scheme}://{parsed.netloc}/",
    }

    if kind == "telegram":
        try:
            resp = await client.get(url, headers=extra_headers, follow_redirects=True, timeout=9.0)
            if resp.status_code == 200:
                posts, is_live = parse_telegram_html(resp.text, sid, name, url)
                return posts, is_live
        except Exception:
            pass
        return [], False

    raw = ""
    try:
        resp = await client.get(url, headers=extra_headers, follow_redirects=True, timeout=10.0)
        if resp.status_code == 200 and len(resp.text) > 150:
            raw = resp.text
        elif resp.status_code in (401, 403, 406, 429, 503):
            raw = await fetch_via_mirror(client, url, extra_headers["User-Agent"])
        else:
            resp.raise_for_status()
            raw = resp.text
    except Exception:
        raw = await fetch_via_mirror(client, url, extra_headers["User-Agent"])
        if not raw:
            raise

    if kind == "rss":
        feed = feedparser.parse(raw)
        items = [
            {
                "text": f"{e.get('title','')}\n{BeautifulSoup(e.get('summary',''), 'html.parser').get_text(' ', strip=True)}"[:3000],
                "link": e.get("link") or url,
                "hash": sha(f"{e.get('title','')}{e.get('summary','')}"),
                "src_id": sid, "src_name": name, "src_url": url
            }
            for e in feed.entries[:40] if len((e.get("title", "") + e.get("summary", "")).strip()) > 30
        ]
        if items:
            return items, True

    soup = BeautifulSoup(raw, "html.parser")
    for bad in soup(["script", "style", "noscript", "svg"]):
        bad.decompose()

    keys = (
        "dance", "dancer", "ballroom", "ballet", "contemporary", "audition", "casting",
        "cruise", "choreographer", "performer", "танец", "танцор", "бальн", "кастинг",
        "danse", "tanz", "danza", "job", "vacancy", "auditions", "contract", "ensemble", "stage"
    )
    out, seen_h = [], set()

    def add_candidate(txt: str, link: str):
        clean = " ".join(txt.split())
        low = clean.lower()
        if 45 <= len(clean) <= 2200 and not is_junk_page_text(low) and not is_expired_text(low) and any(k in low for k in keys):
            h = sha(clean)
            if h not in seen_h:
                seen_h.add(h)
                out.append({"text": clean, "link": link, "hash": h, "src_id": sid, "src_name": name, "src_url": url})

    for card in soup.select("article, .job, .audition, .casting, .card, .post, .listing, li")[:220]:
        txt = card.get_text(" ", strip=True)
        if 45 <= len(txt) <= 1800:
            a = card.find("a", href=True)
            add_candidate(txt, urljoin(url, a["href"]) if a else url)
        if len(out) >= 35:
            break

    sub_links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        atext = " ".join(a.get_text(" ", strip=True).split())
        if urlparse(href).netloc == parsed.netloc and href != url and len(atext) >= 8 and any(
            w in (href + " " + atext).lower() for w in ("audition", "casting", "job", "dancer", "dance", "vacancy", "career")
        ):
            if href not in sub_links:
                sub_links.append(href)
        if len(sub_links) >= 4:
            break

    for sub_url in sub_links:
        if len(out) >= 40:
            break
        try:
            r2 = await client.get(sub_url, headers=extra_headers, follow_redirects=True, timeout=8.0)
            if r2.status_code == 200:
                s2 = BeautifulSoup(r2.text, "html.parser")
                for bad in s2(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
                    bad.decompose()
                add_candidate(s2.get_text(" ", strip=True)[:2000], sub_url)
        except Exception:
            continue

    if not out:
        body_txt = soup.get_text(" ", strip=True)[:2000]
        add_candidate(body_txt, url)

    return out, True


def heuristic_extract(raw_item: dict) -> dict | None:
    txt, low = raw_item["text"], raw_item["text"].lower()
    if is_junk_page_text(low) or is_expired_text(low):
        return None
    dance_markers = (
        "dance", "dancer", "ballroom", "standard", "ballet", "contemporary", "hip-hop",
        "hiphop", "jazz", "musical", "show", "acro", "k-pop", "folk", "salsa", "bachata",
        "cha-cha", "rumba", "samba", "danse", "tanz", "danza", "танец", "танцор", "бальн", "хореограф"
    )
    if not any(m in low for m in dance_markers):
        return None

    genres = sanitize_genres([], f"{raw_item['src_name']} {txt}")
    ctype, region = "other", "other"
    if any(k in low for k in ("cruise", "ship", "liner", "круиз", "лайнер")):
        ctype, region = "cruise", "cruise_global"
    elif any(k in low for k in ("theme park", "park", "resort", "парк", "курорт")):
        ctype = "park"
    elif any(k in low for k in ("tour", "тур")):
        ctype = "tour"
    elif any(k in low for k in ("season", "сезон", "ensemble", "company", "theatre", "theater", "театр")):
        ctype = "season"
    elif any(k in low for k in ("show", "шоу")):
        ctype = "show"

    curr = "EUR" if ("€" in txt or "eur" in low) else ("GBP" if ("£" in txt or "gbp" in low) else "USD")
    period = "week" if any(w in low for w in ("/wk", "per week", "p/w", "weekly", "в неделю")) else "month"
    plausible = [float(x.replace(",", "")) for x in re.findall(r"(?:\$|€|£)\s*(\d{3,5}(?:,\d{3})?)", txt) if 150 <= float(x.replace(",", "")) <= 25000]
    title_line = re.split(r"[.!?\n]", txt)[0][:110].strip() or raw_item["src_name"]
    title_ru = make_ru_fallback_title(title_line, ctype, genres)

    return {
        "is_dance_contract": True,
        "source_language": "ru" if re.search(r"[а-яА-ЯёЁ]", txt) else "en",
        "title_en": title_line,
        "title_ru": title_ru,
        "employer": raw_item["src_name"],
        "country": "",
        "city": "",
        "region": region,
        "genres": genres,
        "contract_type": ctype,
        "couple": True if any(k in low for k in ("couple", "pair", "пара", "дуэт")) else None,
        "compensation": {"amount_min": min(plausible) if plausible else None, "amount_max": max(plausible) if plausible else None, "currency": curr, "period": period},
        "benefits": {
            "housing": any(k in low for k in ("housing", "accommodation", "cabin", "жиль", "проживан")),
            "flights": any(k in low for k in ("flight", "airfare", "flights", "перел", "билет")),
            "meals": any(k in low for k in ("meals", "board", "food", "питан")),
            "visa_sponsored": any(k in low for k in ("visa", "work permit", "виз")),
            "visa_type": "",
        },
        "dates": {"start": "", "duration_months": None, "deadline": ""},
        "requirements": {"height": "", "age": "", "languages": [], "experience": ""},
        "contacts": {"website": raw_item["link"], "email": "", "phone": "", "social": "", "director": ""},
    }


async def gemini_extract_batches(new_items: list[dict], usage_path: Path) -> tuple[dict[str, dict], bool]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or not new_items:
        return {}, False
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    usage = load_json(usage_path, {"date": today, "count": 0})
    if usage.get("date") != today:
        usage = {"date": today, "count": 0}
    max_per_run = int(os.getenv("MAX_GEMINI_CALLS_PER_RUN", "75"))
    daily_cap = int(os.getenv("DAILY_GEMINI_LIMIT", "750"))
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    prompt = (
        "Extract structured dance/performing-arts contract JSON array from input items in any language. "
        "Always return BOTH clear English title_en AND natural Russian title_ru for EVERY contract! "
        "Allowed genre keys only: ballroom, latin, standard, classical, neoclassical, contemporary, "
        "modern, jazz, hiphop, musical, show, acro, kpop, folk. Always include at least one genre key. "
        "Fields per item: index(int), is_dance_contract(bool), source_language(str), title_en(str), title_ru(str), "
        "employer(str), country(str), city(str), region(cruise_global|europe|north_america|asia|middle_east|latin_america|other), "
        "genres(list), contract_type(cruise|park|tour|show|season|gig|other), couple(bool|null), "
        "compensation({amount_min,amount_max,currency,period}), "
        "benefits({housing:bool|null,flights:bool|null,meals:bool|null,visa_sponsored:bool|null,visa_type:str}), "
        "dates({start,duration_months,deadline}), requirements({height,age,languages:[],experience}), "
        "contacts({website,email,phone,social,director}). Return ONLY JSON array."
    )
    out_map, calls, used_ok, batch_size = {}, 0, False, 8
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        for i in range(0, len(new_items), batch_size):
            if calls >= max_per_run or usage["count"] >= daily_cap:
                break
            chunk = new_items[i : i + batch_size]
            body = {
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [{"parts": [{"text": json.dumps([{"index": idx, "url": it["link"], "text": it["text"][:1600]} for idx, it in enumerate(chunk)], ensure_ascii=False)}]}],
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
                    arr = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    if isinstance(arr, list):
                        used_ok = True
                        for row in arr:
                            idx = row.get("index")
                            if isinstance(idx, int) and 0 <= idx < len(chunk):
                                out_map[chunk[idx]["hash"]] = row
                except Exception:
                    pass
                break
    save_json(usage_path, usage)
    return out_map, used_ok


async def collect_web_reviews_for_employer(client: httpx.AsyncClient, emp_name: str, website: str) -> dict:
    pos_items, neg_items = [], []
    seen_texts = set()
    query_url = f"https://r.jina.ai/http://duckduckgo.com/html/?q={quote(emp_name + ' dancer reviews contract')}"
    try:
        r = await client.get(query_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10.0)
        if r.status_code == 200 and len(r.text) > 150:
            lines = [ln.strip() for ln in r.text.splitlines() if len(ln.strip()) > 35]
            pos_kw = ("great pay", "paid on time", "good contract", "helpful", "visa", "housing", "professional", "хорош", "вовремя", "отличн")
            neg_kw = ("unpaid", "scam", "delay", "toxic", "no contract", "overwork", "задерж", "обман", "плох", "проблем")
            for ln in lines[:40]:
                low = ln.lower()
                if emp_name.lower().split()[0] not in low and "dancer" not in low and "cruise" not in low:
                    continue
                clean = re.sub(r"\[[^\]]+\]\([^)]+\)", "", ln).strip(" *-#")[:180]
                if len(clean) < 25 or clean.lower() in seen_texts:
                    continue
                if any(k in low for k in neg_kw):
                    seen_texts.add(clean.lower())
                    neg_items.append({
                        "text": clean,
                        "source_name": "Web Search / Public Discussions",
                        "source_url": website or f"https://duckduckgo.com/?q={quote(emp_name + ' reviews')}"
                    })
                elif any(k in low for k in pos_kw):
                    seen_texts.add(clean.lower())
                    pos_items.append({
                        "text": clean,
                        "source_name": "Web Search / Public Discussions",
                        "source_url": website or f"https://duckduckgo.com/?q={quote(emp_name + ' reviews')}"
                    })
                if len(pos_items) >= 4 and len(neg_items) >= 4:
                    break
    except Exception:
        pass

    return {
        "positive_reviews": pos_items[:5],
        "negative_reviews": neg_items[:5],
        "pos_count": len(pos_items[:5]),
        "neg_count": len(neg_items[:5]),
        "reviews_status": "Web sources checked" if (pos_items or neg_items) else "No public web reviews found",
    }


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
    comp, ben = ext.get("compensation") or {}, ext.get("benefits") or {}
    curr = (comp.get("currency") or "USD").upper()
    rate = fx.get(curr, 1.0)
    nums = [x for x in (comp.get("amount_min"), comp.get("amount_max")) if isinstance(x, (int, float)) and x > 0]
    usd_raw = (sum(nums) / len(nums) / rate) if nums else 0.0
    period, dur = (comp.get("period") or "unknown").lower(), (ext.get("dates") or {}).get("duration_months") or 3
    usd_month = round((usd_raw * 4.33 if period == "week" else (usd_raw * 22.0 if period == "day" else (usd_raw / max(float(dur), 1.0) if period == "contract" else usd_raw))), 2)
    tvs = round(usd_month + (950 if ben.get("housing") else 0) + (180 if ben.get("flights") else 0) + (450 if ben.get("meals") else 0) + (150 if ben.get("visa_sponsored") else 0), 2)

    cnt, low_txt, flags = ext.get("contacts") or {}, raw_item["text"].lower(), []
    if any(p in low_txt for p in ("pay a fee", "registration fee", "оплата за оформление", "взнос за кастинг")):
        flags.append("upfront_payment_mention")
    em = (cnt.get("email") or "").lower()
    if any(em.endswith("@" + d) for d in ("gmail.com", "yahoo.com", "mail.ru", "yandex.ru", "hotmail.com")):
        flags.append("free_email_contact")
    site = cnt.get("website") or emp_site
    if not site:
        flags.append("no_official_website")
    badges = (["High pay"] if tvs >= 3500 else []) + (["Verified"] if verified and not flags else (["Caution"] if flags else []))
    genres = sanitize_genres(ext.get("genres"), f"{raw_item['src_name']} {ext.get('title_en', '')} {ext.get('title_ru', '')} {raw_item['text']}")
    title_en = (ext.get("title_en") or ext.get("title_ru") or "Dance Contract").strip()
    raw_ru = (ext.get("title_ru") or "").strip()
    ctype = ext.get("contract_type") or "other"
    title_ru = raw_ru if (raw_ru and re.search(r"[а-яА-ЯёЁ]", raw_ru)) else make_ru_fallback_title(title_en, ctype, genres)

    return {
        "id": h[:12], "is_demo": False,
        "title": {"en": title_en, "ru": title_ru},
        "employer": emp_name, "employer_canonical": emp_id,
        "location": {"country": ext.get("country") or "", "city": ext.get("city") or "", "region": ext.get("region") or "other"},
        "genres": genres, "contract_type": ctype, "couple": ext.get("couple"),
        "compensation": {"amount_min": comp.get("amount_min"), "amount_max": comp.get("amount_max"), "currency": curr, "period": period, "usd_month_base": usd_month},
        "benefits": {"housing": ben.get("housing"), "flights": ben.get("flights"), "meals": ben.get("meals"), "visa_sponsored": ben.get("visa_sponsored"), "visa_type": ben.get("visa_type") or ""},
        "total_value_score": tvs, "badges": badges, "dates": ext.get("dates") or {"start": "", "duration_months": None, "deadline": ""},
        "requirements": ext.get("requirements") or {"height": "", "age": "", "languages": [], "experience": ""},
        "contacts": {"website": site, "email": cnt.get("email") or "", "phone": cnt.get("phone") or "", "social": cnt.get("social") or "", "director": cnt.get("director") or ""},
        "red_flags": flags, "source_language": ext.get("source_language") or "en",
        "sources": [{"name": raw_item["src_name"], "url": raw_item["link"]}], "scraped_at": now_iso,
    }


def dedup_and_sort(items: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for rec in items:
        rec["genres"] = sanitize_genres(rec.get("genres"), f"{rec['title'].get('en', '')} {rec['title'].get('ru', '')}")
        key = sha(f"{rec['employer_canonical']}|{rec['contract_type']}|{'_'.join(sorted(rec['genres']))}|{(rec['title']['en'] or rec['title']['ru']).lower()[:45]}")[:14]
        if key not in merged:
            rec["id"] = key
            merged[key] = rec
        else:
            cur, known = merged[key], {s["url"] for s in merged[key]["sources"]}
            for s in rec["sources"]:
                if s["url"] not in known:
                    cur["sources"].append(s)
                    known.add(s["url"])
            if rec["total_value_score"] > cur["total_value_score"]:
                cur["total_value_score"], cur["compensation"] = rec["total_value_score"], rec["compensation"]
            for b in rec["badges"]:
                if b not in cur["badges"]:
                    cur["badges"].append(b)
    return sorted(merged.values(), key=lambda x: x["total_value_score"], reverse=True)


async def main():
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

    async with httpx.AsyncClient(timeout=14.0) as client:
        sources = await build_sources_async(client)
        sem = asyncio.Semaphore(16)

        async def bounded_fetch(src: tuple):
            sid, name, url, kind, lang, req_setup = src
            async with sem:
                try:
                    rows, is_live = await fetch_source(client, src)
                    if rows:
                        st, note = "online", ""
                    elif kind == "telegram" and not is_live:
                        st, note = "offline", "Channel not found or web preview disabled"
                    elif kind == "telegram" or req_setup:
                        st, note = "requires-setup", "Preview unavailable / private or restricted"
                    else:
                        st, note = "online", "0 matching items"
                    return rows, {"id": sid, "name": name, "url": url, "lang": lang, "status": st, "count": len(rows), "updated_at": now_iso, "note": note}
                except Exception as e:
                    st = "requires-setup" if ("requires-setup" in str(e) or req_setup) else "error"
                    return [], {"id": sid, "name": name, "url": url, "lang": lang, "status": st, "count": 0, "updated_at": now_iso, "note": str(e)[:150]}

        results = await asyncio.gather(*(bounded_fetch(s) for s in sources))

    collected, health = [], []
    for rows, h_item in results:
        collected.extend(rows)
        health.append(h_item)

    raw_by_hash = {item["hash"]: item for item in collected}
    new_items = [item for h, item in raw_by_hash.items() if h not in seen]
    extracted, gemini_used = await gemini_extract_batches(new_items[:550], CACHE_DIR / "gemini_usage.json")

    parsed_records = []
    for h, item in list(raw_by_hash.items())[:550]:
        ext = extracted.get(h) or heuristic_extract(item)
        if ext:
            rec = normalize_record(h, ext, item, fx, now_iso)
            if rec:
                parsed_records.append(rec)
        seen[h] = now_iso

    final_contracts = dedup_and_sort(parsed_records)

    employers = load_json(DATA_DIR / "employers.json", {})
    unique_emps = {}
    for c in final_contracts:
        unique_emps[c["employer_canonical"]] = (c["employer"], c["contacts"].get("website", ""))

    async with httpx.AsyncClient(timeout=10.0) as client:
        for eid, (ename, eweb) in list(unique_emps.items())[:45]:
            existing = employers.get(eid) or {}
            if not existing.get("positive_reviews") and not existing.get("negative_reviews"):
                rev = await collect_web_reviews_for_employer(client, ename, eweb)
                employers[eid] = {
                    "name": ename,
                    "website": eweb,
                    "positive_reviews": rev["positive_reviews"],
                    "negative_reviews": rev["negative_reviews"],
                    "pos_count": rev["pos_count"],
                    "neg_count": rev["neg_count"],
                    "reviews_status": rev["reviews_status"],
                    "red_flags": [],
                }
            else:
                existing["pos_count"] = len(existing.get("positive_reviews") or [])
                existing["neg_count"] = len(existing.get("negative_reviews") or [])
                employers[eid] = existing

    save_json(DATA_DIR / "contracts.json", final_contracts)
    save_json(DATA_DIR / "employers.json", employers)
    save_json(DATA_DIR / "sources_health.json", health)
    save_json(CACHE_DIR / "seen_hashes.json", seen)
    save_json(DATA_DIR / "meta.json", {
        "last_updated": now_iso, "is_demo_mode": False,
        "gemini_used": gemini_used, "total": len(final_contracts), "sources_total": len(sources)
    })

    (DOCS_DIR / "data").mkdir(parents=True, exist_ok=True)
    for fname in ("contracts.json", "employers.json", "sources_health.json", "meta.json"):
        if (DATA_DIR / fname).exists():
            (DOCS_DIR / "data" / fname).write_text((DATA_DIR / fname).read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
