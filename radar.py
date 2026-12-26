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
    ("backstage_dance", "Backstage — Dance Auditions", "https://www.backstage.com/casting/open-casting-calls/dance-auditions/", "web", "EN", False),
    ("dance_opps_rss", "Dancing Opportunities (RSS)", "https://dancingopportunities.com/category/auditions/feed/", "rss", "EN", False),
    ("dance_opps_web", "Dancing Opportunities", "https://dancingopportunities.com/category/auditions/", "web", "EN", False),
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
    ("stage_dance", "The Stage Jobs — Dance", "https://jobs.thestage.co.uk/jobs/dance/", "web", "EN", False),
    ("danceplug", "DancePlug Auditions", "https://www.danceplug.com/auditions", "web", "EN", False),
    ("mandy_dance", "Mandy — Dance Jobs", "https://www.mandy.com/aa/jobs/dance", "web", "EN", False),
    ("starnow_dance", "StarNow — Dancers", "https://www.starnow.com/casting-calls/dancers/", "web", "EN", False),
    ("casting_networks", "Casting Networks", "https://www.castingnetworks.com/casting-calls/", "web", "EN", True),
    ("au_ditions_web", "au-di-tions.com", "https://au-di-tions.com/", "web", "EN", False),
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

TELEGRAM_CHANNELS = [
    ("talentguideagency", "TG: Talent Guide Official"),
    ("au_di_tions", "TG: au-di-tions.com"),
    ("dance_castings", "TG: Dance Castings"),
    ("dancers_work_abroad", "TG: Dancers Work Abroad"),
    ("casting_ballroom_latin", "TG: Ballroom & Latin Casting"),
    ("cruise_dancers_jobs", "TG: Cruise Dancers Jobs"),
    ("showballet_castings", "TG: Showballet Castings"),
    ("circus_acro_casting", "TG: Circus & Acro Casting"),
    ("asia_dance_contracts", "TG: Asia Dance Contracts"),
    ("middle_east_dancers", "TG: Middle East Dancers"),
    ("musical_auditions_ru", "TG: Musical Auditions RU/EN"),
    ("contemp_auditions", "TG: Contemporary Auditions"),
    ("commercial_dance_jobs", "TG: Commercial Dance Jobs"),
    ("urgent_dancer_casting", "TG: Urgent Dancer Casting"),
    ("choreographer_jobs", "TG: Choreographer Jobs"),
    ("resort_animation_jobs", "TG: Resort & Animation Jobs"),
    ("eu_dance_residencies", "TG: EU Dance Residencies"),
    ("kpop_dancer_auditions", "TG: K-pop Dancer Auditions"),
    ("folk_dance_castings", "TG: Folk Dance Castings"),
    ("talent_agency_calls", "TG: Talent Agency Calls"),
    ("dance_jobs_world", "TG: Dance Jobs World"),
    ("dancer_auditions_ru", "TG: Dancer Auditions RU"),
    ("cruise_contracts_dance", "TG: Cruise Contracts Dance"),
    ("show_dancers_casting", "TG: Show Dancers Casting"),
    ("ballroom_contracts", "TG: Ballroom Contracts"),
    ("latin_dancers_abroad", "TG: Latin Dancers Abroad"),
    ("contemporary_jobs", "TG: Contemporary Jobs"),
    ("ballet_auditions_hub", "TG: Ballet Auditions Hub"),
    ("musical_casting_calls", "TG: Musical Casting Calls"),
    ("resort_dancers_jobs", "TG: Resort Dancers Jobs"),
    ("club_show_dancers", "TG: Club Show Dancers"),
    ("asia_show_contracts", "TG: Asia Show Contracts"),
    ("europe_dance_jobs", "TG: Europe Dance Jobs"),
    ("dubai_dancer_casting", "TG: Dubai Dancer Casting"),
    ("turkey_show_contracts", "TG: Turkey Show Contracts"),
    ("circus_performers_jobs", "TG: Circus Performers Jobs"),
    ("choreographers_castings", "TG: Choreographers Castings"),
    ("dancers_portfolio_jobs", "TG: Dancers Portfolio Jobs"),
    ("commercial_dancers_hub", "TG: Commercial Dancers Hub"),
    ("kpop_trainee_auditions", "TG: K-pop Trainee Auditions"),
    ("folk_ensembles_jobs", "TG: Folk Ensembles Jobs"),
    ("cabaret_dancers_world", "TG: Cabaret Dancers World"),
    ("theme_park_dancers", "TG: Theme Park Dancers"),
    ("hotel_entertainment_jobs", "TG: Hotel Entertainment Jobs"),
    ("animation_team_contracts", "TG: Animation Team Contracts"),
    ("latin_dance_couples", "TG: Latin Dance Couples"),
    ("standard_dance_couples", "TG: Standard Dance Couples"),
    ("dancers_visa_jobs", "TG: Dancers Visa Jobs"),
    ("seasonal_dance_contracts", "TG: Seasonal Dance Contracts"),
    ("touring_dance_companies", "TG: Touring Dance Companies"),
    ("stage_performers_casting", "TG: Stage Performers Casting"),
    ("dancers_network_ru", "TG: Dancers Network RU"),
    ("dancers_network_en", "TG: Dancers Network EN"),
    ("dance_auditions_eu", "TG: Dance Auditions EU"),
    ("dance_auditions_us", "TG: Dance Auditions US"),
    ("dance_auditions_asia", "TG: Dance Auditions Asia"),
    ("dance_auditions_latam", "TG: Dance Auditions LatAm"),
    ("dance_auditions_mena", "TG: Dance Auditions MENA"),
    ("showballet_abroad", "TG: Showballet Abroad"),
    ("dancer_vacancies_daily", "TG: Dancer Vacancies Daily"),
    ("dance_casting_alerts", "TG: Dance Casting Alerts"),
    ("cruise_ship_performers", "TG: Cruise Ship Performers"),
    ("luxury_resort_dancers", "TG: Luxury Resort Dancers"),
    ("dance_teachers_jobs", "TG: Dance Teachers Jobs"),
    ("acro_dancers_casting", "TG: Acro Dancers Casting"),
    ("street_dance_castings", "TG: Street Dance Castings"),
    ("jazz_dancers_casting", "TG: Jazz Dancers Casting"),
    ("modern_dance_jobs", "TG: Modern Dance Jobs"),
    ("dance_festival_calls", "TG: Dance Festival Calls"),
    ("dance_residency_calls", "TG: Dance Residency Calls"),
    ("opera_ballet_auditions", "TG: Opera & Ballet Auditions"),
    ("theatre_dancers_jobs", "TG: Theatre Dancers Jobs"),
    ("entertainment_agencies", "TG: Entertainment Agencies"),
    ("artist_contracts_hub", "TG: Artist Contracts Hub"),
    ("dancer_gigs_worldwide", "TG: Dancer Gigs Worldwide"),
    ("dance_open_calls", "TG: Dance Open Calls"),
    ("performers_casting_ru", "TG: Performers Casting RU"),
    ("performers_casting_en", "TG: Performers Casting EN"),
    ("dance_team_recruit", "TG: Dance Team Recruit"),
    ("show_team_casting", "TG: Show Team Casting"),
    ("ballroom_dancers_global", "TG: Ballroom Dancers Global"),
    ("latin_couples_contracts", "TG: Latin Couples Contracts"),
    ("standard_couples_contracts", "TG: Standard Couples Contracts"),
    ("cruise_entertainment_jobs", "TG: Cruise Entertainment Jobs"),
    ("liner_dancers_ru", "TG: Liner Dancers RU"),
    ("liner_dancers_en", "TG: Liner Dancers EN"),
    ("show_dancers_dubai", "TG: Show Dancers Dubai"),
    ("show_dancers_china", "TG: Show Dancers China"),
    ("show_dancers_korea", "TG: Show Dancers Korea"),
    ("show_dancers_japan", "TG: Show Dancers Japan"),
    ("show_dancers_europe", "TG: Show Dancers Europe"),
    ("show_dancers_spain", "TG: Show Dancers Spain"),
    ("show_dancers_italy", "TG: Show Dancers Italy"),
    ("show_dancers_greece", "TG: Show Dancers Greece"),
    ("show_dancers_egypt", "TG: Show Dancers Egypt"),
    ("show_dancers_thailand", "TG: Show Dancers Thailand"),
    ("show_dancers_vietnam", "TG: Show Dancers Vietnam"),
    ("dance_casting_msk", "TG: Dance Casting MSK"),
    ("dance_casting_spb", "TG: Dance Casting SPB"),
    ("ballet_casting_ru", "TG: Ballet Casting RU"),
    ("contemporary_ru_en", "TG: Contemporary RU/EN"),
    ("dancers_abroad_contracts", "TG: Dancers Abroad Contracts"),
    ("casting_dancers_world", "TG: Casting Dancers World"),
    ("performers_abroad_jobs", "TG: Performers Abroad Jobs"),
    ("dance_contracts_vip", "TG: Dance Contracts VIP"),
    ("luxury_cruise_dancers", "TG: Luxury Cruise Dancers"),
    ("expedition_dancers", "TG: Expedition Dancers"),
    ("river_cruise_dancers", "TG: River Cruise Dancers"),
    ("cabaret_paris_castings", "TG: Cabaret Paris Castings"),
    ("berlin_dance_jobs", "TG: Berlin Dance Jobs"),
    ("london_dance_auditions", "TG: London Dance Auditions"),
    ("nyc_dance_auditions", "TG: NYC Dance Auditions"),
    ("la_dance_auditions", "TG: LA Dance Auditions"),
    ("miami_dance_casting", "TG: Miami Dance Casting"),
    ("las_vegas_show_dancers", "TG: Las Vegas Show Dancers"),
    ("macau_show_castings", "TG: Macau Show Castings"),
    ("singapore_dance_jobs", "TG: Singapore Dance Jobs"),
    ("hongkong_dance_jobs", "TG: Hong Kong Dance Jobs"),
    ("sydney_dance_auditions", "TG: Sydney Dance Auditions"),
    ("toronto_dance_auditions", "TG: Toronto Dance Auditions"),
    ("amsterdam_dance_jobs", "TG: Amsterdam Dance Jobs"),
    ("vienna_dance_auditions", "TG: Vienna Dance Auditions"),
    ("zurich_dance_jobs", "TG: Zurich Dance Jobs"),
    ("madrid_dance_auditions", "TG: Madrid Dance Auditions"),
    ("barcelona_dance_jobs", "TG: Barcelona Dance Jobs"),
    ("rome_dance_auditions", "TG: Rome Dance Auditions"),
    ("milan_dance_auditions", "TG: Milan Dance Auditions"),
    ("athens_dance_jobs", "TG: Athens Dance Jobs"),
    ("istanbul_show_jobs", "TG: Istanbul Show Jobs"),
    ("doha_performers_jobs", "TG: Doha Performers Jobs"),
    ("riyadh_show_castings", "TG: Riyadh Show Castings"),
    ("bahrain_entertainment_jobs", "TG: Bahrain Entertainment Jobs"),
    ("oman_resort_dancers", "TG: Oman Resort Dancers"),
    ("maldives_resort_dancers", "TG: Maldives Resort Dancers"),
    ("mauritius_resort_dancers", "TG: Mauritius Resort Dancers"),
    ("caribbean_cruise_dancers", "TG: Caribbean Cruise Dancers"),
    ("mediterranean_cruise_dancers", "TG: Mediterranean Cruise Dancers"),
    ("baltic_cruise_dancers", "TG: Baltic Cruise Dancers"),
    ("alaska_cruise_dancers", "TG: Alaska Cruise Dancers"),
    ("world_cruise_dancers", "TG: World Cruise Dancers"),
    ("adagio_pairs_casting", "TG: Adagio Pairs Casting"),
    ("aerial_acro_castings", "TG: Aerial & Acro Castings"),
    ("pole_show_dancers", "TG: Pole Show Dancers"),
    ("go_go_club_dancers", "TG: Go-Go Club Dancers"),
    ("hostess_show_dancers", "TG: Hostess Show Dancers"),
    ("dance_auditions_worldwide", "TG: Dance Auditions Worldwide"),
    ("pro_dancers_jobs", "TG: Pro Dancers Jobs"),
    ("cruise_ship_dancers_club", "TG: Cruise Ship Dancers Club"),
    ("ballroom_latin_jobs_world", "TG: Ballroom & Latin Jobs World"),
    ("dance_contracts_abroad", "TG: Dance Contracts Abroad"),
    ("show_ballet_abroad", "TG: Show Ballet Abroad"),
    ("dancers_casting_2026", "TG: Dancers Casting 2026"),
    ("dancers_casting_2027", "TG: Dancers Casting 2027"),
    ("auditions_for_dancers", "TG: Auditions For Dancers"),
    ("work_for_dancers_abroad", "TG: Work For Dancers Abroad"),
    ("international_dance_jobs", "TG: International Dance Jobs"),
    ("dance_vacancy_world", "TG: Dance Vacancy World"),
    ("stage_dancers_abroad", "TG: Stage Dancers Abroad"),
    ("performers_abroad_casting", "TG: Performers Abroad Casting"),
    ("artists_abroad_contracts", "TG: Artists Abroad Contracts"),
    ("dance_casting_global", "TG: Dance Casting Global"),
    ("cruise_auditions_dance", "TG: Cruise Auditions Dance"),
    ("hotel_dancers_abroad", "TG: Hotel Dancers Abroad"),
    ("resort_entertainment_casting", "TG: Resort Entertainment Casting"),
    ("dance_instructors_abroad", "TG: Dance Instructors Abroad"),
    ("choreographers_abroad", "TG: Choreographers Abroad"),
    ("contemporary_dancers_jobs", "TG: Contemporary Dancers Jobs"),
    ("ballet_dancers_auditions", "TG: Ballet Dancers Auditions"),
    ("hiphop_dancers_casting", "TG: Hip-Hop Dancers Casting"),
    ("commercial_dancers_abroad", "TG: Commercial Dancers Abroad"),
    ("cabaret_dancers_abroad", "TG: Cabaret Dancers Abroad"),
    ("acrobatic_dancers_jobs", "TG: Acrobatic Dancers Jobs"),
    ("aerial_dancers_casting", "TG: Aerial Dancers Casting"),
    ("showgirls_dancers_abroad", "TG: Showgirls & Dancers Abroad"),
    ("dance_couples_abroad", "TG: Dance Couples Abroad"),
    ("latin_dancers_jobs", "TG: Latin Dancers Jobs"),
    ("ballroom_dancers_jobs", "TG: Ballroom Dancers Jobs"),
    ("musical_theatre_dancers", "TG: Musical Theatre Dancers"),
    ("theme_park_auditions", "TG: Theme Park Auditions"),
    ("cruise_liner_dancers", "TG: Cruise Liner Dancers"),
    ("yacht_dancers_casting", "TG: Yacht Dancers Casting"),
    ("vip_show_dancers", "TG: VIP Show Dancers"),
    ("nightclub_dancers_abroad", "TG: Nightclub Dancers Abroad"),
    ("beach_club_dancers", "TG: Beach Club Dancers"),
    ("festival_dancers_casting", "TG: Festival Dancers Casting"),
    ("touring_dancers_jobs", "TG: Touring Dancers Jobs"),
    ("seasonal_dancers_abroad", "TG: Seasonal Dancers Abroad"),
    ("dance_company_auditions", "TG: Dance Company Auditions"),
    ("ensemble_dancers_casting", "TG: Ensemble Dancers Casting"),
    ("folk_dancers_abroad", "TG: Folk Dancers Abroad"),
    ("jazz_dancers_abroad", "TG: Jazz Dancers Abroad"),
    ("modern_dancers_abroad", "TG: Modern Dancers Abroad"),
    ("street_dancers_abroad", "TG: Street Dancers Abroad"),
    ("breakdance_casting", "TG: Breakdance Casting"),
    ("heels_dancers_casting", "TG: Heels Dancers Casting"),
    ("bellydance_contracts_abroad", "TG: Bellydance Contracts Abroad"),
    ("oriental_dancers_casting", "TG: Oriental Dancers Casting"),
    ("salsa_bachata_jobs", "TG: Salsa & Bachata Jobs"),
    ("tango_dancers_casting", "TG: Tango Dancers Casting"),
    ("waltz_standard_jobs", "TG: Waltz & Standard Jobs"),
    ("kpop_dancers_abroad", "TG: K-pop Dancers Abroad"),
    ("idol_dancers_casting", "TG: Idol Dancers Casting"),
    ("anime_show_dancers", "TG: Anime & Cosplay Show Dancers"),
    ("circus_dancers_abroad", "TG: Circus Dancers Abroad"),
    ("variety_artists_casting", "TG: Variety Artists Casting"),
    ("magicians_assistants_dance", "TG: Illusion & Dance Acts"),
    ("fire_show_dancers", "TG: Fire Show Dancers"),
    ("led_show_dancers", "TG: LED Show Dancers"),
    ("rollerskate_dancers_casting", "TG: Roller Skate Dancers Casting"),
    ("ice_show_dancers", "TG: Ice Show Dancers"),
    ("water_show_dancers", "TG: Water Show Dancers"),
    ("high_dive_dancers", "TG: Aqua & Dive Performers"),
    ("animation_dancers_turkey", "TG: Animation Dancers Turkey"),
    ("animation_dancers_egypt", "TG: Animation Dancers Egypt"),
    ("animation_dancers_greece", "TG: Animation Dancers Greece"),
    ("animation_dancers_spain", "TG: Animation Dancers Spain"),
    ("animation_dancers_cyprus", "TG: Animation Dancers Cyprus"),
    ("dancers_dubai_uae", "TG: Dancers Dubai & UAE"),
    ("dancers_qatar_doha", "TG: Dancers Qatar & Doha"),
    ("dancers_saudi_riyadh", "TG: Dancers Saudi & Riyadh"),
    ("dancers_bahrain_oman", "TG: Dancers Bahrain & Oman"),
    ("dancers_china_shanghai_beijing", "TG: Dancers China"),
    ("dancers_macau_hk", "TG: Dancers Macau & HK"),
    ("dancers_korea_seoul", "TG: Dancers Korea & Seoul"),
    ("dancers_japan_tokyo", "TG: Dancers Japan & Tokyo"),
    ("dancers_singapore_malaysia", "TG: Dancers Singapore & MY"),
    ("dancers_thailand_phuket", "TG: Dancers Thailand & Phuket"),
    ("dancers_vietnam_nhatrang", "TG: Dancers Vietnam"),
    ("dancers_indonesia_bali", "TG: Dancers Bali & Indonesia"),
    ("dancers_maldives_mauritius", "TG: Dancers Maldives & Mauritius"),
    ("dancers_europe_germany", "TG: Dancers Germany"),
    ("dancers_europe_france", "TG: Dancers France"),
    ("dancers_europe_italy", "TG: Dancers Italy"),
    ("dancers_europe_spain", "TG: Dancers Spain"),
    ("dancers_europe_uk", "TG: Dancers UK & London"),
    ("dancers_europe_netherlands", "TG: Dancers Netherlands"),
    ("dancers_europe_switzerland", "TG: Dancers Switzerland"),
    ("dancers_europe_austria", "TG: Dancers Austria"),
    ("dancers_europe_poland", "TG: Dancers Poland"),
    ("dancers_europe_portugal", "TG: Dancers Portugal"),
    ("dancers_usa_nyc_la", "TG: Dancers USA (NYC / LA / LV)"),
    ("dancers_canada_toronto", "TG: Dancers Canada"),
    ("dancers_australia_sydney", "TG: Dancers Australia"),
    ("dancers_latin_america", "TG: Dancers Latin America"),
    ("dance_auditions_daily_ru", "TG: Dance Auditions Daily RU"),
    ("dance_auditions_daily_en", "TG: Dance Auditions Daily EN"),
    ("dance_jobs_urgent_ru", "TG: Urgent Dance Jobs RU"),
    ("dance_jobs_urgent_en", "TG: Urgent Dance Jobs EN"),
    ("dance_contracts_visa_ru", "TG: Visa Dance Contracts RU"),
    ("dance_contracts_visa_en", "TG: Visa Dance Contracts EN"),
    ("cruise_dancers_2027", "TG: Cruise Dancers 2027"),
    ("show_contracts_2027", "TG: Show Contracts 2027"),
    ("resort_contracts_2027", "TG: Resort Contracts 2027"),
    ("ballroom_couples_2027", "TG: Ballroom Couples 2027"),
]

REAL_COMPANIES_AND_VENUES = [
    ("staatsballett_berlin", "Staatsballett Berlin", "https://www.staatsballett-berlin.de/", "web", "DE/EN"),
    ("bayerisches_ballett", "Bayerisches Staatsballett", "https://www.staatsoper.de/bayerisches-staatsballett", "web", "DE/EN"),
    ("wiener_ballett", "Wiener Staatsballett", "https://www.wiener-staatsballett.at/", "web", "DE/EN"),
    ("teatro_real_es", "Teatro Real Madrid", "https://www.teatroreal.es/", "web", "ES"),
    ("liceu_bcn", "Gran Teatre del Liceu", "https://www.liceubarcelona.cat/", "web", "ES/CA/EN"),
    ("funarte_br", "Funarte Brasil", "https://www.gov.br/funarte/", "web", "PT"),
    ("la_scala_it", "Teatro alla Scala", "https://www.teatroallascala.org/", "web", "IT/EN"),
    ("ballet_jp", "Ballet JP Auditions", "https://www.ballet-jp.com/", "web", "JA"),
    ("nntt_tokyo", "New National Theatre Tokyo", "https://www.nntt.jac.go.jp/", "web", "JA/EN"),
    ("arko_kr", "Arts Council Korea", "https://www.arko.or.kr/", "web", "KO"),
    ("spac_kr", "Seoul Performing Arts", "https://www.spac.or.kr/", "web", "KO"),
    ("chinadance_zh", "China Dance", "https://www.chinadance.cn/", "web", "ZH"),
    ("hkapa_edu", "HKAPA Performing Arts", "https://www.hkapa.edu/", "web", "ZH/EN"),
    ("dubai_opera", "Dubai Opera", "https://www.dubaiopera.com/", "web", "EN/AR"),
    ("bolshoi_ru", "Большой театр", "https://bolshoi.ru/", "web", "RU"),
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


def build_sources() -> list[tuple]:
    items = list(BASE_SOURCES)
    seen_ids = {s[0] for s in items}
    seen_urls = {s[2].rstrip("/") for s in items}

    def add_src(sid: str, name: str, url: str, kind: str, lang: str, req_setup: bool = False):
        norm_u = url.rstrip("/")
        if sid not in seen_ids and norm_u not in seen_urls:
            seen_ids.add(sid)
            seen_urls.add(norm_u)
            items.append((sid, name, url, kind, lang, req_setup))

    for handle, title in TELEGRAM_CHANNELS:
        add_src(f"tg_{handle}", title, f"https://t.me/s/{handle}", "telegram", "RU/EN")

    for sid, name, url, kind, lang in REAL_COMPANIES_AND_VENUES:
        add_src(sid, name, url, kind, lang)

    return items


SOURCES = build_sources()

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
        "id": "demo_ballroom_show_02",
        "is_demo": True,
        "title": {"en": "Featured Show Dancer — Main Stage", "ru": "Солист шоу-балета — главная сцена лайнера"},
        "employer": "Royal Caribbean Productions",
        "employer_canonical": "royal_caribbean",
        "location": {"country": "Global", "city": "Caribbean Route", "region": "cruise_global"},
        "genres": ["jazz", "contemporary", "show"],
        "contract_type": "cruise",
        "couple": False,
        "compensation": {"amount_min": 2800, "amount_max": 3300, "currency": "USD", "period": "month", "usd_month_base": 3050},
        "benefits": {"housing": True, "flights": True, "meals": True, "visa_sponsored": True, "visa_type": "C1/D"},
        "total_value_score": 4780,
        "badges": ["High pay", "Verified", "DEMO"],
        "dates": {"start": "2027-03-01", "duration_months": 7, "deadline": "2027-01-25"},
        "requirements": {"height": "165cm+", "age": "18+", "languages": ["EN"], "experience": "Strong commercial & theatrical stage skills"},
        "contacts": {"website": "https://www.royalcaribbeanproductions.com", "email": "auditions@rccl.com", "phone": "", "social": "", "director": "Production Casting"},
        "red_flags": [],
        "source_language": "en",
        "sources": [{"name": "Royal Caribbean Productions", "url": "https://www.royalcaribbeanproductions.com/auditions"}],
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
}

PWA_HTML = """<!DOCTYPE html>
<html lang="ru" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#000000" />
  <link rel="manifest" href="manifest.json" />
  <title>Dance Contract Radar</title>
  <style>
    :root, [data-theme="dark"] {
      --bg: #000000;
      --elevated: #1C1C1E;
      --elevated-2: #2C2C2E;
      --glass: rgba(28, 28, 30, 0.78);
      --glass-border: rgba(255, 255, 255, 0.12);
      --hairline: rgba(255, 255, 255, 0.09);
      --label: #FFFFFF;
      --secondary: rgba(235, 235, 245, 0.62);
      --tertiary: rgba(235, 235, 245, 0.38);
      --accent: #0A84FF;
      --accent-soft: rgba(10, 132, 255, 0.16);
      --green: #30D158;
      --green-soft: rgba(48, 209, 88, 0.16);
      --amber: #FF9F0A;
      --amber-soft: rgba(255, 159, 10, 0.16);
      --red: #FF453A;
      --red-soft: rgba(255, 69, 58, 0.16);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    }

    [data-theme="light"] {
      --bg: #F2F2F7;
      --elevated: #FFFFFF;
      --elevated-2: #F2F2F7;
      --glass: rgba(255, 255, 255, 0.84);
      --glass-border: rgba(60, 60, 67, 0.14);
      --hairline: rgba(60, 60, 67, 0.12);
      --label: #000000;
      --secondary: rgba(60, 60, 67, 0.68);
      --tertiary: rgba(60, 60, 67, 0.44);
      --accent: #007AFF;
      --accent-soft: rgba(0, 122, 255, 0.12);
      --green: #248A3D;
      --green-soft: rgba(36, 138, 61, 0.12);
      --amber: #C93400;
      --amber-soft: rgba(255, 149, 0, 0.14);
      --red: #D70015;
      --red-soft: rgba(255, 59, 48, 0.12);
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.06);
    }

    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--label);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", system-ui, sans-serif;
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
      transition: background-color 0.2s ease, color 0.2s ease;
    }

    .num { font-variant-numeric: tabular-nums; }

    header {
      position: sticky;
      top: 0;
      z-index: 30;
      background: var(--glass);
      backdrop-filter: saturate(180%) blur(24px);
      -webkit-backdrop-filter: saturate(180%) blur(24px);
      border-bottom: 1px solid var(--hairline);
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
    }

    .brand-title {
      font-size: 1.25rem;
      font-weight: 700;
      letter-spacing: -0.022em;
      margin: 0;
      color: var(--label);
    }

    .meta-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      font-size: 0.8rem;
      color: var(--secondary);
    }

    button, select, input {
      min-height: 36px;
      border-radius: 10px;
      border: 1px solid var(--glass-border);
      background: var(--elevated-2);
      color: var(--label);
      padding: 0 12px;
      font-size: 0.84rem;
      font-family: inherit;
      transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.12s ease;
    }

    button {
      font-weight: 590;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
    }

    button:active { transform: scale(0.98); }
    button:hover, select:hover, input:focus { border-color: var(--accent); outline: none; }

    .btn-primary {
      background: var(--accent);
      color: #FFFFFF;
      border-color: var(--accent);
    }

    .btn-agency {
      background: var(--accent-soft);
      color: var(--accent);
      border-color: transparent;
      font-size: 0.78rem;
      min-height: 30px;
      padding: 0 10px;
      border-radius: 999px;
    }

    .btn-live.on {
      background: var(--green-soft);
      border-color: var(--green);
      color: var(--green);
    }

    .container {
      max-width: 1380px;
      margin: 0 auto;
      padding: 16px 20px 92px;
    }

    .presets {
      display: flex;
      gap: 8px;
      overflow-x: auto;
      padding-bottom: 10px;
      margin-bottom: 12px;
      scrollbar-width: none;
    }
    .presets::-webkit-scrollbar { display: none; }

    .preset-chip {
      white-space: nowrap;
      flex-shrink: 0;
      border-radius: 999px;
      min-height: 32px;
      padding: 0 14px;
      font-size: 0.8rem;
      background: var(--elevated);
    }

    .preset-chip.active {
      background: var(--accent);
      color: #FFFFFF;
      border-color: var(--accent);
    }

    .nav-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 14px;
      align-items: center;
      justify-content: space-between;
      background: var(--elevated);
      border: 1px solid var(--hairline);
      border-radius: 14px;
      padding: 8px 10px;
      box-shadow: var(--shadow);
    }

    .nav-group { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }

    .nav-btn {
      background: transparent;
      border-color: transparent;
      color: var(--secondary);
      border-radius: 9px;
    }

    .nav-btn.active {
      background: var(--accent-soft);
      color: var(--accent);
      border-color: transparent;
    }

    .filters-panel {
      background: var(--elevated);
      border: 1px solid var(--hairline);
      border-radius: 18px;
      padding: 16px;
      margin-bottom: 12px;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
      gap: 12px;
      box-shadow: var(--shadow);
    }

    .field {
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 0.74rem;
      font-weight: 500;
      color: var(--secondary);
    }

    .field input[type="range"] {
      padding: 0;
      min-height: 32px;
      background: transparent;
      border: none;
      accent-color: var(--accent);
    }

    .multi-genres {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      max-height: 78px;
      overflow-y: auto;
      background: var(--elevated-2);
      border: 1px solid var(--glass-border);
      border-radius: 10px;
      padding: 6px;
    }

    .genre-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 0.74rem;
      color: var(--label);
      padding: 3px 8px;
      border-radius: 7px;
      background: var(--elevated);
      cursor: pointer;
    }

    .genre-pill input { min-height: auto; width: auto; margin: 0; padding: 0; accent-color: var(--accent); }

    .active-filters-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 14px;
      align-items: center;
    }

    .active-chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.75rem;
      min-height: 28px;
      padding: 0 11px;
      background: var(--accent-soft);
      border: 1px solid transparent;
      color: var(--accent);
      border-radius: 999px;
      cursor: pointer;
    }

    .kpi-strip {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }

    .kpi-box {
      background: var(--elevated);
      border: 1px solid var(--hairline);
      border-radius: 16px;
      padding: 14px 16px;
      box-shadow: var(--shadow);
    }

    .kpi-label { font-size: 0.74rem; color: var(--secondary); font-weight: 500; }
    .kpi-num { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; color: var(--label); margin-top: 4px; }

    .summary-line {
      font-size: 0.84rem;
      color: var(--secondary);
      margin-bottom: 12px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }

    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(345px, 1fr));
      gap: 16px;
    }

    .card {
      background: var(--elevated);
      border: 1px solid var(--hairline);
      border-radius: 20px;
      padding: 18px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      box-shadow: var(--shadow);
      cursor: pointer;
      transition: transform 0.18s ease, border-color 0.18s ease;
    }

    .card:hover { transform: translateY(-2px); border-color: var(--accent); }
    .card.is-new { border-color: var(--accent); }

    .badges { display: flex; flex-wrap: wrap; gap: 6px; }

    .badge {
      font-size: 0.7rem;
      font-weight: 600;
      padding: 3px 9px;
      border-radius: 999px;
      background: var(--elevated-2);
      color: var(--secondary);
      border: 1px solid var(--hairline);
    }

    .badge.accent { background: var(--accent-soft); color: var(--accent); border-color: transparent; }
    .badge.ok { background: var(--green-soft); color: var(--green); border-color: transparent; }
    .badge.warn { background: var(--amber-soft); color: var(--amber); border-color: transparent; }
    .badge.err { background: var(--red-soft); color: var(--red); border-color: transparent; }

    .info-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
      background: var(--elevated-2);
      border-radius: 14px;
      padding: 10px 12px;
      font-size: 0.8rem;
    }

    .info-cell span { color: var(--tertiary); display: block; font-size: 0.69rem; margin-bottom: 2px; }

    .score-box {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-top: 1px solid var(--hairline);
      padding-top: 10px;
      gap: 10px;
    }

    .score-val { font-size: 1.2rem; font-weight: 700; letter-spacing: -0.02em; color: var(--green); }

    .dossier {
      background: var(--elevated-2);
      border-radius: 14px;
      padding: 12px;
      font-size: 0.78rem;
    }

    .dossier-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 6px; color: var(--secondary); }

    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; padding-top: 4px; }
    .actions button, .actions a, .actions select {
      min-height: 34px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      text-decoration: none;
      border-radius: 10px;
      padding: 0 10px;
      font-size: 0.8rem;
      border: 1px solid var(--glass-border);
      background: var(--elevated-2);
      color: var(--label);
    }

    .mobile-bottom-nav { display: none; }

    .undo-bar {
      position: fixed;
      bottom: 72px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 50;
      background: var(--glass);
      backdrop-filter: saturate(180%) blur(20px);
      border: 1px solid var(--glass-border);
      border-radius: 14px;
      padding: 10px 16px;
      display: none;
      gap: 12px;
      align-items: center;
      box-shadow: var(--shadow);
    }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.52);
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      z-index: 60;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
    }

    .sheet {
      background: var(--elevated);
      border: 1px solid var(--glass-border);
      border-radius: 22px;
      max-width: 680px;
      width: 100%;
      max-height: 90vh;
      overflow-y: auto;
      padding: 22px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
    }

    .sheet-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      border-bottom: 1px solid var(--hairline);
      padding-bottom: 12px;
    }

    .sheet-close {
      min-height: 32px;
      width: 32px;
      padding: 0;
      border-radius: 999px;
      flex-shrink: 0;
    }

    .sheet-section {
      background: var(--elevated-2);
      border-radius: 14px;
      padding: 12px 14px;
      font-size: 0.84rem;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .sheet-section h4 {
      margin: 0 0 2px;
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--tertiary);
    }

    .agency-offer-item {
      border: 1px solid var(--hairline);
      background: var(--elevated);
      border-radius: 14px;
      padding: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      cursor: pointer;
    }
    .agency-offer-item:hover { border-color: var(--accent); }

    .health-table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
    .health-table th, .health-table td { border-bottom: 1px solid var(--hairline); padding: 9px 8px; text-align: left; }
    .health-table th { color: var(--secondary); font-weight: 600; font-size: 0.75rem; }
    .st-online { color: var(--green); }
    .st-error { color: var(--red); }
    .st-requires-setup { color: var(--amber); }

    @media (max-width: 768px) {
      header { padding: 10px 14px; }
      .container { padding: 12px 14px 96px; }
      .grid { grid-template-columns: 1fr; }
      .filters-panel { display: none; }
      .filters-panel.open { display: grid; }
      .modal-backdrop { align-items: flex-end; padding: 0; }
      .sheet { border-radius: 22px 22px 0 0; max-height: 88vh; }
      .mobile-bottom-nav {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 6px;
        position: fixed;
        left: 0;
        right: 0;
        bottom: 0;
        z-index: 45;
        background: var(--glass);
        backdrop-filter: saturate(180%) blur(24px);
        -webkit-backdrop-filter: saturate(180%) blur(24px);
        border-top: 1px solid var(--hairline);
        padding: 8px 10px;
      }
      .mobile-bottom-nav button { min-height: 40px; font-size: 0.78rem; padding: 0 6px; border-radius: 10px; }
    }
  </style>
</head>
<body id="top">
  <header>
    <div>
      <h1 class="brand-title">Dance Contract Radar</h1>
      <div class="meta-bar num">
        <span id="t-freshness"></span>
        <span id="t-new-count" class="badge accent"></span>
        <span id="t-live-status" class="badge"></span>
        <span id="t-offline-pill" class="badge warn" style="display:none">OFFLINE</span>
      </div>
    </div>
    <div class="meta-bar">
      <button id="btn-theme" title="Переключить тему">🌙</button>
      <button class="btn-live" id="btn-auto5">Auto 5s</button>
      <button id="btn-lang">EN / RU</button>
      <button id="btn-reload"></button>
      <button id="btn-profile"></button>
      <button id="btn-export-csv">CSV</button>
      <button id="btn-export-json">JSON</button>
    </div>
  </header>

  <main class="container">
    <div class="presets" id="presets-bar"></div>

    <div class="nav-strip" id="nav-strip">
      <div class="nav-group">
        <button class="nav-btn active" data-view="contracts" id="nav-contracts"></button>
        <button class="nav-btn" data-view="tracker" id="nav-tracker"></button>
        <button class="nav-btn" data-view="health" id="nav-health"></button>
      </div>
      <div class="nav-group">
        <button id="btn-toggle-filters"></button>
        <button id="btn-reset-filters"></button>
        <button id="btn-save-preset"></button>
        <a href="#top" id="btn-up" style="text-decoration:none;border:1px solid var(--glass-border);background:var(--elevated-2);color:var(--label);border-radius:10px;padding:8px 12px;font-size:0.82rem;font-weight:590;"></a>
      </div>
    </div>

    <section class="filters-panel open" id="filters-panel">
      <div class="field"><label id="lbl-search"></label><input id="f-search" type="search" /></div>
      <div class="field"><label id="lbl-source"></label><select id="f-source"></select></div>
      <div class="field"><label id="lbl-genres"></label><div class="multi-genres" id="f-genres-multi"></div></div>
      <div class="field"><label id="lbl-region"></label><select id="f-region"></select></div>
      <div class="field"><label><span id="lbl-minpay"></span>: <span id="v-minpay" class="num">0</span></label><input id="f-minpay" type="range" min="0" max="10000" step="100" value="0" /></div>
      <div class="field"><label id="lbl-type"></label><select id="f-type"></select></div>
      <div class="field"><label id="lbl-couple"></label><select id="f-couple"></select></div>
      <div class="field"><label id="lbl-visa"></label><select id="f-visa"></select></div>
      <div class="field"><label id="lbl-housing"></label><select id="f-housing"></select></div>
      <div class="field"><label id="lbl-flights"></label><select id="f-flights"></select></div>
      <div class="field"><label id="lbl-deadline"></label><select id="f-deadline"></select></div>
      <div class="field"><label id="lbl-neg"></label><select id="f-neg"></select></div>
      <div class="field"><label id="lbl-sort"></label><select id="f-sort"></select></div>
    </section>

    <div class="active-filters-bar" id="active-filters-bar"></div>
    <div class="kpi-strip num" id="kpi-strip"></div>
    <div class="summary-line" id="contracts-summary"></div>
    <section id="view-contracts" class="grid"></section>
    <section id="view-tracker" style="display:none"></section>
    <section id="view-health" style="display:none"></section>
  </main>

  <nav class="mobile-bottom-nav" id="mob-nav" aria-label="Navigation"></nav>

  <div class="undo-bar" id="undo-bar">
    <span id="undo-text"></span>
    <button class="btn-primary" id="btn-undo">Undo</button>
  </div>

  <!-- iOS Contract Detail Sheet Modal -->
  <div class="modal-backdrop" id="detail-modal">
    <div class="sheet" id="detail-sheet"></div>
  </div>

  <!-- Agency Offers Sheet Modal -->
  <div class="modal-backdrop" id="agency-modal">
    <div class="sheet" id="agency-sheet"></div>
  </div>

  <!-- Profile Modal -->
  <div class="modal-backdrop" id="profile-modal">
    <div class="sheet" style="max-width:480px;">
      <h3 id="pm-title" style="margin:0;font-size:1.05rem;font-weight:700;"></h3>
      <label class="field"><span id="pm-genres-lbl"></span><input id="p-genres" placeholder="latin, standard, ballroom" /></label>
      <label class="field"><span id="pm-height-lbl"></span><input id="p-height" type="number" placeholder="170" /></label>
      <label class="field"><span id="pm-age-lbl"></span><input id="p-age" type="number" placeholder="24" /></label>
      <label class="field"><span id="pm-pass-lbl"></span><input id="p-passports" placeholder="RU, EU, UA" /></label>
      <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:4px;">
        <button id="p-close"></button><button class="btn-primary" id="p-save"></button>
      </div>
    </div>
  </div>

  <script>
    const I18N = {
      ru: {
        docTitle: "Dance Contract Radar",
        loading: "Загрузка...", updatedAgo: (h) => `обновлено ${h} ч назад`, noData: "нет данных",
        newSinceVisit: (n) => `Новых: ${n}`,
        reload: "Обновить", profile: "Профиль %",
        contracts: "Контракты", tracker: "Трекер заявок", sourcesTab: (n) => `Источники (${n})`,
        filtersBtn: "Фильтры", resetAll: "Сбросить", savePreset: "+ Пресет", upBtn: "↑ Вверх",
        searchLbl: "Поиск", searchPh: "круиз, latin, Berlin...",
        sourceLbl: "Источник (предложений в скобках)", allSources: (n) => `Все источники (${n})`,
        genresLbl: "Жанры (можно выбрать несколько)", regionLbl: "Регион",
        regions: [["", "Все регионы"], ["cruise_global", "Круизы / Worldwide"], ["europe", "Европа"], ["north_america", "Северная Америка"], ["asia", "Азия"], ["middle_east", "Ближний Восток"], ["latin_america", "Латинская Америка"], ["other", "Другое"]],
        minPayLbl: "Мин. Value/мес", typeLbl: "Тип контракта",
        types: [["", "Любой тип"], ["cruise", "Круиз"], ["park", "Парк"], ["tour", "Тур"], ["show", "Шоу"], ["season", "Сезон"], ["gig", "Разовый"], ["other", "Другое"]],
        coupleLbl: "Пара (Couple)", coupleOpts: [["", "Не важно"], ["true", "Да (Couple)"], ["false", "Соло / Нет"]],
        visaLbl: "Виза спонсируется", housingLbl: "Жильё", flightsLbl: "Перелёт",
        anyYes: [["", "Не важно"], ["true", "Да"]],
        deadlineLbl: "Дедлайн до (дней)", deadlineOpts: [["", "Любой"], ["7", "7 дней"], ["14", "14 дней"], ["30", "30 дней"]],
        negLbl: "Антискам / Негатив", negOpts: [["", "Все"], ["no_caution", "Без Caution"], ["only_verified", "Только Verified"]],
        sortLbl: "Сортировка", sortOpts: [["score", "Total Value Score (USD/мес)"], ["pay", "Базовый гонорар USD/мес"], ["deadline", "Ближайший дедлайн"]],
        activeFilters: (n) => `Активные фильтры (${n}):`,
        kpiTotal: "Всего контрактов", kpiPay: "Со ставкой / оплатой", kpiCouple: "Для пар (Couple)", kpiLive: "Живых источников",
        shownSummary: (a, b) => `Показано: <b class="num">${a}</b> из <b class="num">${b}</b>`, showHidden: (n) => `Показать скрытые (${n})`,
        emptyContracts: "Нет контрактов по текущим фильтрам. Нажмите «Все контракты» или «Сбросить».",
        genresCard: "Жанры", locCard: "Локация / Регион", basePayCard: "Базовая ставка", notSpecified: "Не указана",
        condCard: "Условия", housingShort: "Жильё", visaShort: "Виза", flightsShort: "Перелёт",
        tvsLabel: "Total Value Score", dossierTitle: "Досье работодателя", noReviews: "— (источники не найдены)",
        posReviews: "Положительные", negReviews: "Отрицательные",
        trackerSelect: "Трекер статуса...", hideBtn: "Скрыть", statusUpdated: "Статус обновлён", hiddenMsg: "Скрыто",
        agencyOffersBtn: (n) => `Все предложения агентства (${n})`,
        detailReq: "Требования", detailDates: "Даты и дедлайн", detailContacts: "Контакты и ссылки", detailBenefits: "Компенсация и бонусы",
        trackerEmpty: "В трекере пока нет записей.",
        thSource: "Источник", thLang: "Яз.", thStatus: "Статус", thOffers: "Предложений", thUpdated: "Обновлено", thLink: "Ссылка", findings: "находок", hoursShort: "ч",
        mobContracts: "Контракты", mobFilters: "Фильтры", mobTracker: "Трекер",
        pmTitle: "Локальный профиль артиста", pmGenres: "Жанры:", pmHeight: "Рост (см):", pmAge: "Возраст:", pmPass: "Паспорта:", pmClose: "Закрыть", pmSave: "Сохранить",
        presetPrompt: "Название своего пресета:",
        presets: {
          all_contracts: "Все контракты", ballroom_couple: "Бальная пара — Latin + Standard, couple=true",
          classical: "Классика", neoclassical: "Неоклассика", contemporary: "Контемп", modern: "Модерн",
          jazz: "Джаз", hiphop: "Хип-хоп/стрит", ballroom: "Бальные", musical: "Мюзикл/шоу",
          acro: "Акро", kpop: "K-pop", folk: "Народные"
        },
        genreNames: {
          ballroom: "Бальные", latin: "Латина", standard: "Стандарт", classical: "Классика",
          neoclassical: "Неоклассика", contemporary: "Контемп", modern: "Модерн", jazz: "Джаз",
          hiphop: "Хип-хоп/стрит", musical: "Мюзикл", show: "Шоу", acro: "Акро", kpop: "K-pop", folk: "Народные"
        },
        statuses: { saved: "Сохранено", applied: "Отправлено", audition: "Прослушивание", offer: "Оффер", rejected: "Отказ" }
      },
      en: {
        docTitle: "Dance Contract Radar",
        loading: "Loading...", updatedAgo: (h) => `updated ${h}h ago`, noData: "no data",
        newSinceVisit: (n) => `New: ${n}`,
        reload: "Reload", profile: "Profile %",
        contracts: "Contracts", tracker: "Tracker", sourcesTab: (n) => `Sources (${n})`,
        filtersBtn: "Filters", resetAll: "Reset", savePreset: "+ Preset", upBtn: "↑ Top",
        searchLbl: "Search", searchPh: "cruise, latin, Berlin...",
        sourceLbl: "Source (offers count in brackets)", allSources: (n) => `All sources (${n})`,
        genresLbl: "Genres (multi-select)", regionLbl: "Region",
        regions: [["", "All regions"], ["cruise_global", "Cruises / Worldwide"], ["europe", "Europe"], ["north_america", "North America"], ["asia", "Asia"], ["middle_east", "Middle East"], ["latin_america", "Latin America"], ["other", "Other"]],
        minPayLbl: "Min. Value/mo", typeLbl: "Contract type",
        types: [["", "Any type"], ["cruise", "Cruise"], ["park", "Theme Park"], ["tour", "Tour"], ["show", "Show"], ["season", "Season"], ["gig", "Gig"], ["other", "Other"]],
        coupleLbl: "Couple", coupleOpts: [["", "Any"], ["true", "Yes (Couple)"], ["false", "Solo / No"]],
        visaLbl: "Visa sponsored", housingLbl: "Housing", flightsLbl: "Flights",
        anyYes: [["", "Any"], ["true", "Yes"]],
        deadlineLbl: "Deadline within (days)", deadlineOpts: [["", "Any"], ["7", "7 days"], ["14", "14 days"], ["30", "30 days"]],
        negLbl: "Anti-scam / Flags", negOpts: [["", "All"], ["no_caution", "No Caution"], ["only_verified", "Verified only"]],
        sortLbl: "Sort by", sortOpts: [["score", "Total Value Score (USD/mo)"], ["pay", "Base pay USD/mo"], ["deadline", "Nearest deadline"]],
        activeFilters: (n) => `Active filters (${n}):`,
        kpiTotal: "Total contracts", kpiPay: "With salary / pay", kpiCouple: "Couples", kpiLive: "Online sources",
        shownSummary: (a, b) => `Showing: <b class="num">${a}</b> of <b class="num">${b}</b>`, showHidden: (n) => `Show hidden (${n})`,
        emptyContracts: "No contracts match current filters. Click 'All contracts' or 'Reset'.",
        genresCard: "Genres", locCard: "Location / Region", basePayCard: "Base pay", notSpecified: "Not specified",
        condCard: "Benefits", housingShort: "Housing", visaShort: "Visa", flightsShort: "Flights",
        tvsLabel: "Total Value Score", dossierTitle: "Employer dossier", noReviews: "— (no sources found)",
        posReviews: "Positive", negReviews: "Negative",
        trackerSelect: "Tracker status...", hideBtn: "Hide", statusUpdated: "Status updated", hiddenMsg: "Hidden",
        agencyOffersBtn: (n) => `All agency offers (${n})`,
        detailReq: "Requirements", detailDates: "Dates & Deadline", detailContacts: "Contacts & Links", detailBenefits: "Compensation & Benefits",
        trackerEmpty: "No tracked contracts yet.",
        thSource: "Source", thLang: "Lang", thStatus: "Status", thOffers: "Offers", thUpdated: "Updated", thLink: "Link", findings: "found", hoursShort: "h",
        mobContracts: "Contracts", mobFilters: "Filters", mobTracker: "Tracker",
        pmTitle: "Local Performer Profile", pmGenres: "Genres:", pmHeight: "Height (cm):", pmAge: "Age:", pmPass: "Passports:", pmClose: "Close", pmSave: "Save",
        presetPrompt: "Custom preset name:",
        presets: {
          all_contracts: "All contracts", ballroom_couple: "Ballroom Couple — Latin + Standard, couple=true",
          classical: "Classical", neoclassical: "Neoclassical", contemporary: "Contemporary", modern: "Modern",
          jazz: "Jazz", hiphop: "Hip-hop / Street", ballroom: "Ballroom", musical: "Musical / Show",
          acro: "Acro / Circus", kpop: "K-pop", folk: "Folk"
        },
        genreNames: {
          ballroom: "Ballroom", latin: "Latin", standard: "Standard", classical: "Ballet",
          neoclassical: "Neoclassical", contemporary: "Contemporary", modern: "Modern", jazz: "Jazz",
          hiphop: "Hip-hop/Street", musical: "Musical", show: "Show", acro: "Acro", kpop: "K-pop", folk: "Folk"
        },
        statuses: { saved: "Saved", applied: "Applied", audition: "Audition", offer: "Offer", rejected: "Rejected" }
      }
    };

    const GENRES_LIST = Object.keys(I18N.ru.genreNames);
    const BUILTIN_PRESETS = [
      { id: "all_contracts", genres: [], couple: "" },
      { id: "ballroom_couple", genres: ["latin", "standard", "ballroom"], couple: "true" },
      { id: "classical", genres: ["classical"], couple: "" },
      { id: "neoclassical", genres: ["neoclassical"], couple: "" },
      { id: "contemporary", genres: ["contemporary"], couple: "" },
      { id: "modern", genres: ["modern"], couple: "" },
      { id: "jazz", genres: ["jazz"], couple: "" },
      { id: "hiphop", genres: ["hiphop"], couple: "" },
      { id: "ballroom", genres: ["ballroom"], couple: "" },
      { id: "musical", genres: ["musical", "show"], couple: "" },
      { id: "acro", genres: ["acro"], couple: "" },
      { id: "kpop", genres: ["kpop"], couple: "" },
      { id: "folk", genres: ["folk"], couple: "" },
    ];
    const SYNONYMS = {
      ballroom: ["ballroom", "бальн", "standard", "latin"], latin: ["latin", "латин", "salsa", "bachata", "cha"],
      standard: ["standard", "стандарт", "waltz", "tango", "foxtrot"], contemporary: ["contemporary", "контемп", "современн"],
      classical: ["classical", "ballet", "классик", "балет"], musical: ["musical", "мюзикл", "show", "шоу"],
      hiphop: ["hiphop", "hip-hop", "хип-хоп", "street", "стрит"],
    };
    const STATUSES = ["saved", "applied", "audition", "offer", "rejected"];

    let state = {
      theme: localStorage.getItem("dcr_theme") || (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"),
      lang: localStorage.getItem("dcr_lang") || "ru", contracts: [], employers: {}, health: [], meta: {},
      tracker: JSON.parse(localStorage.getItem("dcr_tracker") || "{}"),
      hidden: JSON.parse(localStorage.getItem("dcr_hidden") || "[]"),
      customPresets: JSON.parse(localStorage.getItem("dcr_presets") || "[]"),
      profile: JSON.parse(localStorage.getItem("dcr_profile") || "{}"),
      seenIds: new Set(JSON.parse(localStorage.getItem("dcr_seen_ids") || "[]")),
      selectedGenres: new Set(),
      activePreset: "all_contracts", lastAction: null, auto5Timer: null, auto5On: false,
    };

    const applyTheme = () => {
      document.documentElement.setAttribute("data-theme", state.theme);
      document.getElementById("btn-theme").textContent = state.theme === "dark" ? "☀️" : "🌙";
      localStorage.setItem("dcr_theme", state.theme);
    };

    const L = () => I18N[state.lang] || I18N.ru;

    const saveLocal = () => {
      localStorage.setItem("dcr_lang", state.lang);
      localStorage.setItem("dcr_tracker", JSON.stringify(state.tracker));
      localStorage.setItem("dcr_hidden", JSON.stringify(state.hidden));
      localStorage.setItem("dcr_presets", JSON.stringify(state.customPresets));
      localStorage.setItem("dcr_profile", JSON.stringify(state.profile));
      localStorage.setItem("dcr_seen_ids", JSON.stringify([...state.seenIds]));
    };

    const fillSelect = (id, pairs) => {
      const el = document.getElementById(id);
      const prev = el.value;
      el.innerHTML = pairs.map(([v, txt]) => `<option value="${v}">${txt}</option>`).join("");
      if ([...el.options].some(o => o.value === prev)) el.value = prev;
    };

    const applyStaticTranslations = () => {
      const d = L();
      document.documentElement.lang = state.lang;
      document.title = d.docTitle;
      document.getElementById("btn-reload").textContent = d.reload;
      document.getElementById("btn-profile").textContent = d.profile;
      document.getElementById("nav-contracts").textContent = d.contracts;
      document.getElementById("nav-tracker").textContent = d.tracker;
      document.getElementById("btn-toggle-filters").textContent = d.filtersBtn;
      document.getElementById("btn-reset-filters").textContent = d.resetAll;
      document.getElementById("btn-save-preset").textContent = d.savePreset;
      document.getElementById("btn-up").textContent = d.upBtn;

      document.getElementById("lbl-search").textContent = d.searchLbl;
      document.getElementById("f-search").placeholder = d.searchPh;
      document.getElementById("lbl-source").textContent = d.sourceLbl;
      document.getElementById("lbl-genres").textContent = d.genresLbl;
      document.getElementById("lbl-region").textContent = d.regionLbl;
      document.getElementById("lbl-minpay").textContent = d.minPayLbl;
      document.getElementById("lbl-type").textContent = d.typeLbl;
      document.getElementById("lbl-couple").textContent = d.coupleLbl;
      document.getElementById("lbl-visa").textContent = d.visaLbl;
      document.getElementById("lbl-housing").textContent = d.housingLbl;
      document.getElementById("lbl-flights").textContent = d.flightsLbl;
      document.getElementById("lbl-deadline").textContent = d.deadlineLbl;
      document.getElementById("lbl-neg").textContent = d.negLbl;
      document.getElementById("lbl-sort").textContent = d.sortLbl;

      fillSelect("f-region", d.regions);
      fillSelect("f-type", d.types);
      fillSelect("f-couple", d.coupleOpts);
      fillSelect("f-visa", d.anyYes);
      fillSelect("f-housing", d.anyYes);
      fillSelect("f-flights", d.anyYes);
      fillSelect("f-deadline", d.deadlineOpts);
      fillSelect("f-neg", d.negOpts);
      fillSelect("f-sort", d.sortOpts);

      document.getElementById("pm-title").textContent = d.pmTitle;
      document.getElementById("pm-genres-lbl").textContent = d.pmGenres;
      document.getElementById("pm-height-lbl").textContent = d.pmHeight;
      document.getElementById("pm-age-lbl").textContent = d.pmAge;
      document.getElementById("pm-pass-lbl").textContent = d.pmPass;
      document.getElementById("p-close").textContent = d.pmClose;
      document.getElementById("p-save").textContent = d.pmSave;

      document.getElementById("mob-nav").innerHTML = `
        <button onclick="switchView('contracts')">${d.mobContracts}</button>
        <button onclick="toggleFiltersMobile()">${d.mobFilters}</button>
        <button onclick="toggleAuto5()">Auto 5s</button>
        <button onclick="switchView('tracker')">${d.mobTracker}</button>`;
    };

    const initGenreCheckboxes = () => {
      const gNames = L().genreNames;
      const box = document.getElementById("f-genres-multi");
      box.innerHTML = GENRES_LIST.map(val => `
        <label class="genre-pill">
          <input type="checkbox" value="${val}" ${state.selectedGenres.has(val) ? "checked" : ""} onchange="toggleGenre('${val}', this.checked)" />
          <span>${gNames[val] || val}</span>
        </label>`).join("");
    };

    window.toggleGenre = (g, checked) => {
      if (checked) state.selectedGenres.add(g); else state.selectedGenres.delete(g);
      renderAll();
    };

    const getEmployerCounts = () => {
      const counts = new Map();
      for (const c of state.contracts) {
        if (state.hidden.includes(c.id)) continue;
        const eid = c.employer_canonical || c.employer;
        counts.set(eid, (counts.get(eid) || 0) + 1);
      }
      return counts;
    };

    const getSourceOfferCounts = () => {
      const counts = new Map();
      for (const c of state.contracts) {
        if (state.hidden.includes(c.id)) continue;
        for (const s of (c.sources || [])) {
          const key = s.name || s.url;
          if (key) counts.set(key, (counts.get(key) || 0) + 1);
        }
      }
      for (const h of state.health) {
        if (!counts.has(h.name)) counts.set(h.name, h.count || 0);
      }
      return counts;
    };

    const rebuildSourceSelect = () => {
      const d = L();
      const sel = document.getElementById("f-source");
      const prev = sel.value;
      const counts = getSourceOfferCounts();
      const sorted = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
      const totalOffers = state.contracts.filter(c => !state.hidden.includes(c.id)).length;
      sel.innerHTML = `<option value="">${d.allSources(totalOffers)}</option>` + sorted.map(([name, cnt]) =>
        `<option value="${name.replace(/"/g, "&quot;")}" ${prev === name ? "selected" : ""}>${name} (${cnt})</option>`
      ).join("");
    };

    window.openDetailSheet = (id) => {
      const c = state.contracts.find(x => x.id === id);
      if (!c) return;
      const d = L();
      const title = (state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en || c.title?.ru;
      const emp = state.employers[c.employer_canonical] || { positive_reviews: [], negative_reviews: [] };
      const basePay = c.compensation?.usd_month_base || 0;
      const curStatus = state.tracker[c.id] || "";
      const stLabels = d.statuses;
      const empOffersCount = getEmployerCounts().get(c.employer_canonical || c.employer) || 1;

      const srcLinks = (c.sources || []).map(s => `<a href="${s.url}" target="_blank" rel="noopener" style="color:var(--accent);text-decoration:none;word-break:break-all;">${s.name}</a>`).join("<br/>");
      const req = c.requirements || {};
      const dt = c.dates || {};
      const cnt = c.contacts || {};

      document.getElementById("detail-sheet").innerHTML = `
        <div class="sheet-header">
          <div>
            <div class="badges" style="margin-bottom:6px;">
              ${(c.badges || []).map(b => `<span class="badge ${b === "Verified" ? "ok" : (b === "Caution" ? "warn" : "accent")}">${b}</span>`).join("")}
            </div>
            <h2 style="margin:0;font-size:1.2rem;letter-spacing:-0.02em;">${title}</h2>
            <div style="color:var(--secondary);font-size:0.86rem;margin-top:4px;">${c.employer} · ${c.contract_type}${c.couple ? " · Couple" : ""}</div>
            ${empOffersCount > 1 ? `<button class="btn-agency" style="margin-top:8px;" onclick="closeModal('detail-modal');openAgencySheet('${c.employer_canonical || c.employer}')">${d.agencyOffersBtn(empOffersCount)}</button>` : ""}
          </div>
          <button class="sheet-close" onclick="closeModal('detail-modal')">✕</button>
        </div>

        <div class="sheet-section">
          <h4>${d.detailBenefits}</h4>
          <div style="display:flex;justify-content:space-between;align-items:baseline;">
            <span>${d.tvsLabel}</span>
            <strong class="score-val num">~$${Math.round(c.total_value_score || 0)}/mo</strong>
          </div>
          <div>${d.basePayCard}: <b class="num">${basePay > 0 ? `~$${Math.round(basePay)}/mo (${c.compensation?.amount_min || "?"}–${c.compensation?.amount_max || "?"} ${c.compensation?.currency || "USD"})` : d.notSpecified}</b></div>
          <div>${d.housingShort}: <b>${c.benefits?.housing ? "✓ Да" : "—"}</b> · ${d.flightsShort}: <b>${c.benefits?.flights ? "✓ Да" : "—"}</b> · Питание: <b>${c.benefits?.meals ? "✓ Да" : "—"}</b> · ${d.visaShort}: <b>${c.benefits?.visa_sponsored ? `✓ ${c.benefits?.visa_type || "Да"}` : "—"}</b></div>
        </div>

        <div class="sheet-section">
          <h4>${d.detailDates}</h4>
          <div>Старт: <b>${dt.start || "—"}</b> · Длительность: <b>${dt.duration_months ? dt.duration_months + " мес." : "—"}</b> · Дедлайн: <b>${dt.deadline || "—"}</b></div>
          <div>${d.locCard}: <b>${[c.location?.city, c.location?.country].filter(Boolean).join(", ") || c.location?.region || "—"}</b></div>
        </div>

        <div class="sheet-section">
          <h4>${d.detailReq}</h4>
          <div>Рост: <b>${req.height || "—"}</b> · Возраст: <b>${req.age || "—"}</b> · Языки: <b>${(req.languages || []).join(", ") || "—"}</b></div>
          <div>Опыт: <b>${req.experience || "—"}</b></div>
          <div>${d.genresCard}: <b>${(c.genres || []).map(g => d.genreNames[g] || g).join(", ") || "—"}</b></div>
        </div>

        <div class="sheet-section">
          <h4>${d.detailContacts}</h4>
          ${cnt.website ? `<div>Сайт: <a href="${cnt.website}" target="_blank" style="color:var(--accent)">${cnt.website}</a></div>` : ""}
          ${cnt.email ? `<div>Email: <a href="mailto:${cnt.email}" style="color:var(--accent)">${cnt.email}</a></div>` : ""}
          ${cnt.phone ? `<div>Телефон: <b>${cnt.phone}</b></div>` : ""}
          ${cnt.director ? `<div>Контакт / директор: <b>${cnt.director}</b></div>` : ""}
          <div>Источники:<br/>${srcLinks || "—"}</div>
        </div>

        <div class="sheet-section">
          <h4>${d.dossierTitle}</h4>
          <div class="dossier-cols">
            <div><b style="color:var(--green)">${d.posReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${(emp.positive_reviews || []).length ? emp.positive_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>"}</ul></div>
            <div><b style="color:var(--amber)">${d.negReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${(emp.negative_reviews || []).length ? emp.negative_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>"}</ul></div>
          </div>
          ${(c.red_flags || []).length ? `<div style="color:var(--red);margin-top:4px">Red flags: ${c.red_flags.join(", ")}</div>` : ""}
        </div>

        <div class="actions" style="justify-content:space-between;">
          <select onchange="setTrackerStatus('${c.id}', this.value)">
            <option value="">${d.trackerSelect}</option>
            ${STATUSES.map(st => `<option value="${st}" ${curStatus === st ? "selected" : ""}>${stLabels[st]}</option>`).join("")}
          </select>
          <div style="display:flex;gap:8px;">
            <button onclick="icsById('${c.id}')">.ics</button>
            <button onclick="hideById('${c.id}');closeModal('detail-modal')">${d.hideBtn}</button>
          </div>
        </div>`;
      document.getElementById("detail-modal").style.display = "flex";
    };

    window.openAgencySheet = (empKey) => {
      const d = L();
      const offers = state.contracts.filter(c => !state.hidden.includes(c.id) && (c.employer_canonical === empKey || c.employer === empKey));
      if (!offers.length) return;
      const empName = offers[0].employer || empKey;
      const emp = state.employers[empKey] || { positive_reviews: [], negative_reviews: [], website: "" };

      document.getElementById("agency-sheet").innerHTML = `
        <div class="sheet-header">
          <div>
            <span class="badge accent">Агентство · ${offers.length} предл.</span>
            <h2 style="margin:6px 0 2px;font-size:1.2rem;letter-spacing:-0.02em;">${empName}</h2>
            ${emp.website ? `<a href="${emp.website}" target="_blank" style="color:var(--accent);font-size:0.84rem;text-decoration:none;">${emp.website}</a>` : ""}
          </div>
          <button class="sheet-close" onclick="closeModal('agency-modal')">✕</button>
        </div>

        <div class="sheet-section">
          <h4>${d.dossierTitle}</h4>
          <div class="dossier-cols">
            <div><b style="color:var(--green)">${d.posReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${(emp.positive_reviews || []).length ? emp.positive_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>"}</ul></div>
            <div><b style="color:var(--amber)">${d.negReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${(emp.negative_reviews || []).length ? emp.negative_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>"}</ul></div>
          </div>
        </div>

        <div class="sheet-section">
          <h4>Все предложения (${offers.length})</h4>
          <div style="display:flex;flex-direction:column;gap:8px;">
            ${offers.map(c => {
              const t = (state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en || c.title?.ru;
              return `
                <div class="agency-offer-item" onclick="closeModal('agency-modal');openDetailSheet('${c.id}')">
                  <div>
                    <div style="font-weight:600;font-size:0.9rem;">${t}</div>
                    <div style="color:var(--secondary);font-size:0.76rem;margin-top:2px;">${(c.genres || []).map(g => d.genreNames[g] || g).join(", ")} · ${c.contract_type} ${c.couple ? "· Couple" : ""}</div>
                  </div>
                  <div class="num" style="font-weight:700;color:var(--green);white-space:nowrap;">~$${Math.round(c.total_value_score || 0)}/mo</div>
                </div>`;
            }).join("")}
          </div>
        </div>`;
      document.getElementById("agency-modal").style.display = "flex";
    };

    window.closeModal = (id) => { document.getElementById(id).style.display = "none"; };

    ["detail-modal", "agency-modal", "profile-modal"].forEach(id => {
      document.getElementById(id).addEventListener("click", (e) => {
        if (e.target.id === id) closeModal(id);
      });
    });

    window.switchView = (v) => {
      document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.view === v));
      document.getElementById("view-contracts").style.display = v === "contracts" ? "grid" : "none";
      document.getElementById("view-tracker").style.display = v === "tracker" ? "block" : "none";
      document.getElementById("view-health").style.display = v === "health" ? "block" : "none";
    };

    window.toggleFiltersMobile = () => {
      const panel = document.getElementById("filters-panel");
      panel.classList.toggle("open");
      panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    };

    window.toggleAuto5 = () => {
      state.auto5On = !state.auto5On;
      const btn = document.getElementById("btn-auto5");
      const badge = document.getElementById("t-live-status");
      if (state.auto5On) {
        btn.classList.add("on"); badge.textContent = "Auto 5s: ON";
        loadData(); state.auto5Timer = setInterval(loadData, 5000);
      } else {
        btn.classList.remove("on"); badge.textContent = "Auto 5s: OFF";
        if (state.auto5Timer) { clearInterval(state.auto5Timer); state.auto5Timer = null; }
      }
    };

    const showUndo = (msg, undoFn) => {
      state.lastAction = undoFn;
      const bar = document.getElementById("undo-bar");
      document.getElementById("undo-text").textContent = msg;
      bar.style.display = "flex";
      clearTimeout(window._undoTimer);
      window._undoTimer = setTimeout(() => { bar.style.display = "none"; }, 6000);
    };

    document.getElementById("btn-undo").onclick = () => {
      if (state.lastAction) { state.lastAction(); state.lastAction = null; document.getElementById("undo-bar").style.display = "none"; renderAll(); }
    };

    const daysUntil = (d) => d ? Math.ceil((new Date(d) - new Date()) / 86400000) : null;

    const matchScore = (c) => {
      const p = state.profile || {};
      let pts = 0, max = 0;
      if (p.genres?.length) { max += 50; if ((c.genres || []).some(g => p.genres.includes(g.toLowerCase()))) pts += 50; }
      if (p.age) { max += 25; const m = (c.requirements?.age || "").match(/(\\d+)/); if (!m || Number(p.age) >= Number(m[1])) pts += 25; }
      if (p.height) { max += 25; pts += 25; }
      return max ? Math.round((pts / max) * 100) : null;
    };

    const resetAllFilters = () => {
      ["f-search", "f-source", "f-region", "f-type", "f-couple", "f-visa", "f-housing", "f-flights", "f-deadline", "f-neg"].forEach(id => { document.getElementById(id).value = ""; });
      document.getElementById("f-minpay").value = "0"; document.getElementById("v-minpay").textContent = "0";
      document.getElementById("f-sort").value = "score";
      state.selectedGenres.clear();
      state.activePreset = "all_contracts";
      initGenreCheckboxes();
      renderAll();
    };

    const matchesSingleGenre = (c, genre) => {
      const syns = SYNONYMS[genre] || [genre];
      const blob = `${c.title?.en || ""} ${c.title?.ru || ""} ${(c.genres || []).join(" ")}`.toLowerCase();
      return (c.genres || []).some(g => syns.some(s => g.toLowerCase().includes(s) || s.includes(g.toLowerCase()))) || syns.some(s => blob.includes(s));
    };

    const getFilteredContracts = () => {
      const q = document.getElementById("f-search").value.trim().toLowerCase();
      const srcSel = document.getElementById("f-source").value;
      const region = document.getElementById("f-region").value;
      const minPay = Number(document.getElementById("f-minpay").value || 0);
      const cType = document.getElementById("f-type").value;
      const couple = document.getElementById("f-couple").value;
      const visa = document.getElementById("f-visa").value;
      const housing = document.getElementById("f-housing").value;
      const flights = document.getElementById("f-flights").value;
      const dlDays = Number(document.getElementById("f-deadline").value || 0);
      const negMode = document.getElementById("f-neg").value;
      const sortBy = document.getElementById("f-sort").value;
      const activeGenres = [...state.selectedGenres];

      let list = state.contracts.filter(c => {
        if (state.hidden.includes(c.id) || (c.total_value_score || 0) < minPay) return false;
        if (srcSel && !(c.sources || []).some(s => (s.name || s.url) === srcSel)) return false;
        if (region && c.location?.region !== region) return false;
        if (cType && c.contract_type !== cType) return false;
        if (couple === "true" && c.couple !== true) return false;
        if (couple === "false" && c.couple === true) return false;
        if (visa === "true" && !c.benefits?.visa_sponsored) return false;
        if (housing === "true" && !c.benefits?.housing) return false;
        if (flights === "true" && !c.benefits?.flights) return false;
        if (activeGenres.length && !activeGenres.some(g => matchesSingleGenre(c, g))) return false;
        if (dlDays > 0) { const d = daysUntil(c.dates?.deadline); if (d === null || d < 0 || d > dlDays) return false; }
        if (negMode === "no_caution" && (c.badges || []).includes("Caution")) return false;
        if (negMode === "only_verified" && !(c.badges || []).includes("Verified")) return false;
        if (q && !JSON.stringify(c).toLowerCase().includes(q)) return false;
        return true;
      });
      if (sortBy === "pay") list.sort((a, b) => (b.compensation?.usd_month_base || 0) - (a.compensation?.usd_month_base || 0));
      else if (sortBy === "deadline") list.sort((a, b) => (daysUntil(a.dates?.deadline) ?? 9999) - (daysUntil(b.dates?.deadline) ?? 9999));
      else list.sort((a, b) => (b.total_value_score || 0) - (a.total_value_score || 0));
      return list;
    };

    const renderActiveFilterChips = () => {
      const d = L();
      const chips = [];
      const q = document.getElementById("f-search").value.trim();
      const src = document.getElementById("f-source").value;
      const reg = document.getElementById("f-region").value;
      const minp = Number(document.getElementById("f-minpay").value || 0);
      const tp = document.getElementById("f-type").value;
      const cp = document.getElementById("f-couple").value;
      const dl = document.getElementById("f-deadline").value;
      const neg = document.getElementById("f-neg").value;

      if (q) chips.push([`${d.searchLbl}: ${q}`, () => { document.getElementById("f-search").value = ""; }]);
      if (src) chips.push([`${d.thSource}: ${src}`, () => { document.getElementById("f-source").value = ""; }]);
      for (const g of state.selectedGenres) chips.push([`${d.genresCard}: ${d.genreNames[g] || g}`, () => { state.selectedGenres.delete(g); initGenreCheckboxes(); }]);
      if (reg) chips.push([`${d.regionLbl}: ${reg}`, () => { document.getElementById("f-region").value = ""; }]);
      if (minp > 0) chips.push([`${d.minPayLbl}: $${minp}`, () => { document.getElementById("f-minpay").value = "0"; document.getElementById("v-minpay").textContent = "0"; }]);
      if (tp) chips.push([`${d.typeLbl}: ${tp}`, () => { document.getElementById("f-type").value = ""; }]);
      if (cp) chips.push([`${d.coupleLbl}: ${cp}`, () => { document.getElementById("f-couple").value = ""; }]);
      if (document.getElementById("f-visa").value === "true") chips.push([`${d.visaShort} ✓`, () => { document.getElementById("f-visa").value = ""; }]);
      if (document.getElementById("f-housing").value === "true") chips.push([`${d.housingShort} ✓`, () => { document.getElementById("f-housing").value = ""; }]);
      if (document.getElementById("f-flights").value === "true") chips.push([`${d.flightsShort} ✓`, () => { document.getElementById("f-flights").value = ""; }]);
      if (dl) chips.push([`${d.deadlineLbl} <= ${dl}`, () => { document.getElementById("f-deadline").value = ""; }]);
      if (neg) chips.push([`${d.negLbl}: ${neg}`, () => { document.getElementById("f-neg").value = ""; }]);

      const bar = document.getElementById("active-filters-bar");
      bar.innerHTML = chips.length
        ? `<span style="font-size:0.76rem;color:var(--secondary)">${d.activeFilters(chips.length)}</span>` + chips.map(([lbl], idx) =>
            `<button class="active-chip" onclick="removeChip(${idx})">${lbl} ✕</button>`
          ).join("")
        : "";
      window._chipRemovers = chips.map(([, fn]) => fn);
    };

    window.removeChip = (idx) => {
      if (window._chipRemovers?.[idx]) { window._chipRemovers[idx](); renderAll(); }
    };

    const downloadIcs = (c) => {
      const title = (state.lang === "ru" ? c.title?.ru : c.title?.en) || "Audition";
      const dt = (c.dates?.deadline || c.dates?.start || "20270201").replace(/-/g, "");
      const ics = ["BEGIN:VCALENDAR","VERSION:2.0","BEGIN:VEVENT",`UID:${c.id}@radar`,`DTSTART;VALUE=DATE:${dt}`,`SUMMARY:${title} — ${c.employer}`,`DESCRIPTION:${c.sources?.[0]?.url || ""}`,"END:VEVENT","END:VCALENDAR"].join("\\r\\n");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar" })); a.download = `${c.id}.ics`; a.click();
    };

    const renderKpi = (items) => {
      const d = L();
      const withPay = items.filter(c => (c.compensation?.usd_month_base || 0) > 0).length;
      const couples = items.filter(c => c.couple === true).length;
      const onlineSrc = state.health.filter(h => h.status === "online").length;
      const totalSrc = state.health.length || state.meta?.sources_total || 350;
      document.getElementById("kpi-strip").innerHTML = `
        <div class="kpi-box"><div class="kpi-label">${d.kpiTotal}</div><div class="kpi-num">${items.length}</div></div>
        <div class="kpi-box"><div class="kpi-label">${d.kpiPay}</div><div class="kpi-num">${withPay}</div></div>
        <div class="kpi-box"><div class="kpi-label">${d.kpiCouple}</div><div class="kpi-num">${couples}</div></div>
        <div class="kpi-box"><div class="kpi-label">${d.kpiLive}</div><div class="kpi-num">${onlineSrc} / ${totalSrc}</div></div>`;
    };

    const renderPresets = () => {
      const pNames = L().presets;
      const bar = document.getElementById("presets-bar"); bar.innerHTML = "";
      const all = [...BUILTIN_PRESETS.map(p => ({ ...p, name: pNames[p.id] || p.id })), ...state.customPresets];
      all.forEach(p => {
        const b = document.createElement("button");
        b.className = "preset-chip" + (state.activePreset === p.id ? " active" : "");
        b.textContent = p.name;
        b.onclick = () => {
          state.activePreset = p.id;
          state.selectedGenres = new Set(p.genres || []);
          document.getElementById("f-couple").value = p.couple || "";
          initGenreCheckboxes();
          renderAll();
        };
        bar.appendChild(b);
      });
    };

    const renderContracts = () => {
      const d = L();
      rebuildSourceSelect();
      renderActiveFilterChips();
      const wrap = document.getElementById("view-contracts"), summary = document.getElementById("contracts-summary");
      const visibleTotal = state.contracts.filter(c => !state.hidden.includes(c.id)).length, items = getFilteredContracts();
      renderKpi(items);
      summary.innerHTML = `<span>${d.shownSummary(items.length, visibleTotal)}</span>` + (state.hidden.length ? `<button onclick="unhideAll()">${d.showHidden(state.hidden.length)}</button>` : "");
      if (!items.length) { wrap.innerHTML = `<div class="card"><p>${d.emptyContracts}</p></div>`; return; }

      const newlyAdded = items.filter(c => !state.seenIds.has(c.id));
      document.getElementById("t-new-count").textContent = d.newSinceVisit(newlyAdded.length);
      const stLabels = d.statuses;
      const counts = getSourceOfferCounts();
      const empCounts = getEmployerCounts();

      wrap.innerHTML = items.map(c => {
        const isNew = !state.seenIds.has(c.id);
        const title = (state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en || c.title?.ru;
        const emp = state.employers[c.employer_canonical] || { positive_reviews: [], negative_reviews: [] };
        const dLeft = daysUntil(c.dates?.deadline);
        const dlBadge = dLeft !== null && dLeft >= 0 && dLeft <= 7 ? `<span class="badge warn">Closing soon (${dLeft}d)</span>` : (dLeft !== null && dLeft > 7 ? `<span class="badge">Deadline: ${c.dates.deadline}</span>` : "");
        const badgesHtml = (c.badges || []).map(b => `<span class="badge ${b === "Verified" ? "ok" : (b === "Caution" ? "warn" : "accent")}">${b}</span>`).join("") + dlBadge;
        const basePay = c.compensation?.usd_month_base || 0;
        const posList = (emp.positive_reviews || []).length ? emp.positive_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>";
        const negList = (emp.negative_reviews || []).length ? emp.negative_reviews.map(x => `<li>${x}</li>`).join("") : "<li>—</li>";
        const hasAnyRev = (emp.positive_reviews || []).length || (emp.negative_reviews || []).length;
        const pct = matchScore(c), curStatus = state.tracker[c.id] || "";
        const srcLinks = (c.sources || []).map(s => `<a href="${s.url}" target="_blank" rel="noopener" onclick="event.stopPropagation()" style="color:var(--accent);text-decoration:none;">${s.name} (${counts.get(s.name) ?? 1})</a>`).join(" · ");
        const empKey = c.employer_canonical || c.employer;
        const empN = empCounts.get(empKey) || 1;

        return `
          <article class="card ${isNew ? "is-new" : ""}" onclick="openDetailSheet('${c.id}')">
            <div class="badges">${isNew ? `<span class="badge accent">NEW</span>` : ""}${pct !== null ? `<span class="badge ok">${pct}% match</span>` : ""}${badgesHtml}</div>
            <div>
              <div style="font-size:1.03rem;font-weight:650;letter-spacing:-0.015em;">${title}</div>
              <div style="color:var(--secondary);font-size:0.83rem;margin-top:2px;">${c.employer} · ${c.contract_type} ${c.couple ? "· Couple" : ""}</div>
              ${empN > 1 ? `<button class="btn-agency" style="margin-top:6px;" onclick="event.stopPropagation();openAgencySheet('${empKey}')">${d.agencyOffersBtn(empN)}</button>` : ""}
            </div>
            <div class="info-grid">
              <div class="info-cell"><span>${d.genresCard}</span>${(c.genres || []).map(g => d.genreNames[g] || g).join(", ") || "—"}</div>
              <div class="info-cell"><span>${d.locCard}</span>${[c.location?.city, c.location?.country].filter(Boolean).join(", ") || c.location?.region || "—"}</div>
              <div class="info-cell num"><span>${d.basePayCard}</span>${basePay > 0 ? `~$${Math.round(basePay)}/mo` : d.notSpecified}</div>
              <div class="info-cell num"><span>${d.condCard}</span>${d.housingShort}:${c.benefits?.housing ? "✓" : "—"} · ${d.visaShort}:${c.benefits?.visa_sponsored ? "✓" : "—"} · ${d.flightsShort}:${c.benefits?.flights ? "✓" : "—"}</div>
            </div>
            <div class="score-box">
              <div class="num"><div style="font-size:0.72rem;color:var(--secondary)">${d.tvsLabel}</div><div class="score-val">~$${Math.round(c.total_value_score || 0)}/mo</div></div>
              <div style="font-size:0.78rem;color:var(--secondary);text-align:right;">${srcLinks}</div>
            </div>
            <div class="dossier">
              <strong style="font-weight:600;">${d.dossierTitle}</strong>${!hasAnyRev ? `<div style="color:var(--tertiary);margin-top:4px">${d.noReviews}</div>` : ""}
              <div class="dossier-cols">
                <div><b style="color:var(--green)">${d.posReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${posList}</ul></div>
                <div><b style="color:var(--amber)">${d.negReviews}</b><ul style="margin:4px 0 0 16px;padding:0">${negList}</ul></div>
              </div>
              ${(c.red_flags || []).length ? `<div style="color:var(--red);margin-top:6px">Red flags: ${c.red_flags.join(", ")}</div>` : ""}
            </div>
            <div class="actions" onclick="event.stopPropagation()">
              <select onchange="setTrackerStatus('${c.id}', this.value)">
                <option value="">${d.trackerSelect}</option>
                ${STATUSES.map(st => `<option value="${st}" ${curStatus === st ? "selected" : ""}>${stLabels[st]}</option>`).join("")}
              </select>
              <button onclick="icsById('${c.id}')">.ics</button>
              <button onclick="hideById('${c.id}')">${d.hideBtn}</button>
            </div>
          </article>`;
      }).join("");
      items.forEach(c => state.seenIds.add(c.id)); saveLocal();
    };

    window.unhideAll = () => { state.hidden = []; saveLocal(); renderContracts(); };
    window.setTrackerStatus = (id, st) => { const d = L(); const prev = state.tracker[id] || ""; if (st) state.tracker[id] = st; else delete state.tracker[id]; saveLocal(); showUndo(d.statusUpdated, () => { if (prev) state.tracker[id] = prev; else delete state.tracker[id]; saveLocal(); }); };
    window.icsById = (id) => { const c = state.contracts.find(x => x.id === id); if (c) downloadIcs(c); };
    window.hideById = (id) => { const d = L(); if (!state.hidden.includes(id)) { state.hidden.push(id); saveLocal(); renderContracts(); showUndo(d.hiddenMsg, () => { state.hidden = state.hidden.filter(x => x !== id); saveLocal(); }); } };

    const renderTracker = () => {
      const d = L();
      const wrap = document.getElementById("view-tracker"), entries = Object.entries(state.tracker), stLabels = d.statuses;
      wrap.innerHTML = !entries.length ? `<div class="card"><p style="margin:0;color:var(--secondary)">${d.trackerEmpty}</p></div>` : `<div class="grid">` + entries.map(([id, st]) => {
        const c = state.contracts.find(x => x.id === id), title = c ? ((state.lang === "ru" ? c.title?.ru : c.title?.en) || c.title?.en) : id;
        return `<div class="card" onclick="openDetailSheet('${id}')"><span class="badge accent">${stLabels[st] || st}</span><strong style="font-size:0.98rem">${title}</strong><span style="color:var(--secondary);font-size:0.83rem">${c?.employer || ""}</span></div>`;
      }).join("") + `</div>`;
    };

    const renderHealth = () => {
      const d = L();
      const total = state.health.length || state.meta?.sources_total || 350;
      const counts = getSourceOfferCounts();
      document.getElementById("nav-health").textContent = d.sourcesTab(total);
      const rows = state.health.map(h => {
        const cls = h.status === "online" ? "st-online" : (h.status === "requires-setup" ? "st-requires-setup" : "st-error");
        const hrs = h.updated_at ? Math.max(0, Math.round((Date.now() - new Date(h.updated_at)) / 3600000)) + " " + d.hoursShort : "—";
        const offers = counts.get(h.name) ?? (h.count ?? 0);
        return `<tr><td>${h.name}</td><td>${h.lang || ""}</td><td class="${cls}"><b>${h.status}</b> (${d.findings}: ${h.count ?? 0})</td><td class="num"><b>${offers}</b></td><td class="num">${hrs}</td><td><a href="${h.url}" target="_blank" style="color:var(--accent);text-decoration:none;">URL</a></td></tr>`;
      }).join("");
      document.getElementById("view-health").innerHTML = `<div class="card" style="overflow-x:auto"><table class="health-table"><thead><tr><th>${d.thSource}</th><th>${d.thLang}</th><th>${d.thStatus}</th><th>${d.thOffers}</th><th>${d.thUpdated}</th><th>${d.thLink}</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    };

    const renderFreshness = () => {
      const d = L();
      const upd = state.meta?.last_updated;
      const ago = upd ? d.updatedAgo(Math.max(0, Math.round((Date.now() - new Date(upd)) / 3600000))) : d.noData;
      document.getElementById("t-freshness").textContent = ago + (state.meta?.gemini_used ? " · Gemini ON" : " · Heuristic") + (state.meta?.is_demo_mode ? " · DEMO" : "");
      document.getElementById("t-live-status").textContent = state.auto5On ? "Auto 5s: ON" : "Auto 5s: OFF";
    };

    const renderAll = () => { applyStaticTranslations(); initGenreCheckboxes(); renderPresets(); renderFreshness(); renderContracts(); renderTracker(); renderHealth(); };

    async function fetchJsonSmart(relPath) {
      for (const u of ["./" + relPath, "../" + relPath, "/dance-contract-radar/" + relPath, "/dance-contract-radar/docs/" + relPath]) {
        try { const r = await fetch(u + "?t=" + Date.now()); if (r.ok) return await r.json(); } catch (_) {}
      }
      throw new Error("no json");
    }

    async function loadData() {
      try {
        const [cData, eData, hData, mData] = await Promise.all([
          fetchJsonSmart("data/contracts.json"), fetchJsonSmart("data/employers.json").catch(() => ({})),
          fetchJsonSmart("data/sources_health.json").catch(() => []), fetchJsonSmart("data/meta.json").catch(() => ({})),
        ]);
        state.contracts = Array.isArray(cData) ? cData : []; state.employers = eData || {}; state.health = Array.isArray(hData) ? hData : []; state.meta = mData || {};
        document.getElementById("t-offline-pill").style.display = "none";
      } catch (_) { document.getElementById("t-offline-pill").style.display = "inline-block"; }
      renderAll();
    }

    applyTheme();
    document.getElementById("btn-theme").onclick = () => { state.theme = state.theme === "dark" ? "light" : "dark"; applyTheme(); };
    applyStaticTranslations();
    initGenreCheckboxes();
    document.getElementById("btn-auto5").onclick = toggleAuto5;
    document.getElementById("btn-lang").onclick = () => { state.lang = state.lang === "ru" ? "en" : "ru"; saveLocal(); renderAll(); };
    document.getElementById("btn-reload").onclick = loadData;
    document.getElementById("btn-reset-filters").onclick = resetAllFilters;
    document.getElementById("btn-toggle-filters").onclick = () => document.getElementById("filters-panel").classList.toggle("open");
    document.getElementById("btn-save-preset").onclick = () => {
      const name = prompt(L().presetPrompt); if (!name) return;
      const id = "custom_" + Date.now();
      state.customPresets.push({ id, name, genres: [...state.selectedGenres], couple: document.getElementById("f-couple").value });
      state.activePreset = id; saveLocal(); renderPresets();
    };
    document.querySelectorAll(".nav-btn").forEach(btn => { btn.onclick = () => switchView(btn.dataset.view); });
    ["f-search", "f-source", "f-region", "f-minpay", "f-type", "f-couple", "f-visa", "f-housing", "f-flights", "f-deadline", "f-neg", "f-sort"].forEach(id => {
      document.getElementById(id).addEventListener("input", () => {
        if (id === "f-minpay") document.getElementById("v-minpay").textContent = document.getElementById(id).value;
        renderContracts();
      });
    });
    document.getElementById("btn-profile").onclick = () => {
      document.getElementById("p-genres").value = (state.profile.genres || []).join(", ");
      document.getElementById("p-height").value = state.profile.height || ""; document.getElementById("p-age").value = state.profile.age || "";
      document.getElementById("p-passports").value = (state.profile.passports || []).join(", "); document.getElementById("profile-modal").style.display = "flex";
    };
    document.getElementById("p-close").onclick = () => { document.getElementById("profile-modal").style.display = "none"; };
    document.getElementById("p-save").onclick = () => {
      state.profile = {
        genres: document.getElementById("p-genres").value.split(",").map(s => s.trim().toLowerCase()).filter(Boolean),
        height: document.getElementById("p-height").value.trim(), age: document.getElementById("p-age").value.trim(),
        passports: document.getElementById("p-passports").value.split(",").map(s => s.trim().toUpperCase()).filter(Boolean),
      };
      saveLocal(); document.getElementById("profile-modal").style.display = "none"; renderContracts();
    };
    document.getElementById("btn-export-json").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(getFilteredContracts(), null, 2)], { type: "application/json" })); a.download = "contracts.json"; a.click(); };
    document.getElementById("btn-export-csv").onclick = () => {
      const rows = getFilteredContracts().map(c => `"${(c.title?.ru || c.title?.en || "").replace(/"/g, '""')}","${c.employer}",${c.total_value_score},"${c.location?.country || ""}"`);
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["Title,Employer,TotalValueUSDMonth,Country\\n" + rows.join("\\n")], { type: "text/csv" })); a.download = "contracts.csv"; a.click();
    };
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
    loadData();
  </script>
</body>
</html>
"""

PWA_MANIFEST = json.dumps({
    "name": "Dance Contract Radar", "short_name": "ContractRadar", "start_url": "./index.html",
    "display": "standalone", "background_color": "#000000", "theme_color": "#000000", "icons": []
}, indent=2)

PWA_SW = """const CACHE_NAME = 'dcr-v7';
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(['./', './index.html', './manifest.json']))));
self.addEventListener('fetch', e => e.respondWith(fetch(e.request).then(res => { const clone = res.clone(); caches.open(CACHE_NAME).then(c => c.put(e.request, clone)); return res; }).catch(() => caches.match(e.request))));
"""


def ensure_pwa_files():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for fname, content in (("index.html", PWA_HTML), ("manifest.json", PWA_MANIFEST), ("sw.js", PWA_SW)):
        (DOCS_DIR / fname).write_text(content, encoding="utf-8")


def sha(txt: str) -> str:
    return hashlib.sha256(" ".join(txt.lower().split()).encode("utf-8")).hexdigest()


def load_json(p: Path, default):
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8"))
        except Exception: pass
    return default


def save_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def is_junk_page_text(low: str) -> bool:
    return any(m in low for m in ("cookie policy", "privacy policy", "accept all cookies", "search results", "no matching jobs", "sign in to continue", "create an account to view"))


def is_expired_text(low: str) -> bool:
    return any(m in low for m in ("closed audition", "audition closed", "positions filled", "casting closed"))


def parse_telegram_html(raw: str, sid: str, name: str, url: str) -> list[dict]:
    soup = BeautifulSoup(raw, "html.parser")
    out = []
    for wrap in reversed(soup.select(".tgme_widget_message_wrap")):
        el = wrap.select_one(".tgme_widget_message_text")
        if not el:
            continue
        txt = el.get_text("\n", strip=True)
        if len(txt) > 30 and not is_expired_text(txt.lower()):
            lnk_el = wrap.select_one(".tgme_widget_message_date")
            link = lnk_el["href"] if lnk_el and lnk_el.has_attr("href") else url
            out.append({"text": txt[:3000], "link": link, "hash": sha(txt), "src_id": sid, "src_name": name, "src_url": url})
        if len(out) >= 40:
            break
    if not out and "t.me" not in raw[:80] and len(raw) > 200:
        # Fallback for plain/markdown mirror responses from r.jina.ai
        blocks = [b.strip() for b in re.split(r"\n{2,}", raw) if len(b.strip()) > 60]
        for b in blocks[:25]:
            if not is_expired_text(b.lower()) and not is_junk_page_text(b.lower()):
                out.append({"text": b[:2000], "link": url, "hash": sha(b), "src_id": sid, "src_name": name, "src_url": url})
    return out


async def fetch_source(client: httpx.AsyncClient, src: tuple) -> list[dict]:
    sid, name, url, kind, lang, req_setup = src
    if kind == "meta_api":
        tok, pids = os.getenv("META_ACCESS_TOKEN", "").strip(), [x.strip() for x in os.getenv("META_PAGE_IDS", "").split(",") if x.strip()]
        if not tok or not pids: raise RuntimeError("requires-setup: META_ACCESS_TOKEN / META_PAGE_IDS not set")
        out = []
        for pid in pids:
            r = await client.get(f"https://graph.facebook.com/v20.0/{pid}/feed?fields=message,permalink_url,created_time&limit=15&access_token={tok}")
            r.raise_for_status()
            for row in r.json().get("data", []):
                msg = (row.get("message") or "").strip()
                if len(msg) > 25: out.append({"text": msg[:3000], "link": row.get("permalink_url") or url, "hash": sha(msg), "src_id": sid, "src_name": name, "src_url": url})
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
                            if nxt.startswith("user-agent:"): break
                            if nxt == "disallow: /": raise PermissionError("Disallowed by robots.txt")
        except PermissionError: raise
        except Exception: pass

    await asyncio.sleep(0.08)
    extra_headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://t.me/" if kind == "telegram" else f"{parsed.scheme}://{parsed.netloc}/",
    }

    if kind == "telegram":
        out = []
        try:
            resp = await client.get(url, headers=extra_headers, follow_redirects=True, timeout=10.0)
            if resp.status_code == 200:
                out = parse_telegram_html(resp.text, sid, name, url)
        except Exception:
            pass
        if not out:
            try:
                clean_u = url.replace("https://", "").replace("http://", "")
                r_mirror = await client.get(f"https://r.jina.ai/http://{clean_u}", headers={"User-Agent": extra_headers["User-Agent"]}, timeout=12.0)
                if r_mirror.status_code == 200 and len(r_mirror.text) > 80:
                    out = parse_telegram_html(r_mirror.text, sid, name, url)
            except Exception:
                pass
        return out

    resp = await client.get(url, headers=extra_headers, follow_redirects=True)
    resp.raise_for_status()
    raw = resp.text

    if kind == "rss":
        feed = feedparser.parse(raw)
        return [{"text": f"{e.get('title','')}\n{BeautifulSoup(e.get('summary',''), 'html.parser').get_text(' ', strip=True)}"[:3000],
                 "link": e.get("link") or url, "hash": sha(f"{e.get('title','')}{e.get('summary','')}"), "src_id": sid, "src_name": name, "src_url": url}
                for e in feed.entries[:40] if len((e.get("title", "") + e.get("summary", "")).strip()) > 30]

    soup = BeautifulSoup(raw, "html.parser")
    for bad in soup(["script", "style", "noscript", "svg"]): bad.decompose()

    keys = ("dance", "dancer", "ballroom", "ballet", "contemporary", "audition", "casting", "cruise", "choreographer", "performer", "танец", "танцор", "бальн", "кастинг", "danse", "tanz", "danza", "job", "vacancy", "auditions", "contract")
    out, seen_h = [], set()

    def add_candidate(txt: str, link: str):
        clean = " ".join(txt.split())
        low = clean.lower()
        if 45 <= len(clean) <= 2200 and not is_junk_page_text(low) and not is_expired_text(low) and any(k in low for k in keys):
            h = sha(clean)
            if h not in seen_h: seen_h.add(h); out.append({"text": clean, "link": link, "hash": h, "src_id": sid, "src_name": name, "src_url": url})

    for card in soup.select("article, .job, .audition, .casting, .card, .post, .listing, li")[:220]:
        txt = card.get_text(" ", strip=True)
        if 45 <= len(txt) <= 1800:
            a = card.find("a", href=True)
            add_candidate(txt, urljoin(url, a["href"]) if a else url)
        if len(out) >= 35: break

    sub_links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        atext = " ".join(a.get_text(" ", strip=True).split())
        if urlparse(href).netloc == parsed.netloc and href != url and len(atext) >= 8 and any(w in (href + " " + atext).lower() for w in ("audition", "casting", "job", "dancer", "dance", "vacancy")):
            if href not in sub_links: sub_links.append(href)
        if len(sub_links) >= 5: break

    for sub_url in sub_links:
        if len(out) >= 40: break
        try:
            r2 = await client.get(sub_url, headers=extra_headers, follow_redirects=True, timeout=9.0)
            if r2.status_code == 200:
                s2 = BeautifulSoup(r2.text, "html.parser")
                for bad in s2(["script", "style", "noscript", "svg", "nav", "footer", "header"]): bad.decompose()
                add_candidate(s2.get_text(" ", strip=True)[:2000], sub_url)
        except Exception: continue
    return out


def heuristic_extract(raw_item: dict) -> dict | None:
    txt, low = raw_item["text"], raw_item["text"].lower()
    if is_junk_page_text(low) or is_expired_text(low): return None
    dance_markers = ("dance", "dancer", "ballroom", "standard", "ballet", "contemporary", "hip-hop", "hiphop", "jazz", "musical", "show", "acro", "k-pop", "folk", "salsa", "bachata", "cha-cha", "rumba", "samba", "danse", "tanz", "danza", "танец", "танцор", "бальн", "хореограф")
    if not any(m in low for m in dance_markers): return None

    genre_rules = {
        "ballroom": ["ballroom", "бальн", "standard", "стандарт"],
        "latin": ["latin dance", "ballroom & latin", "ballroom and latin", "salsa", "bachata", "cha-cha", "rumba", "samba", "латин"],
        "standard": ["standard", "стандарт", "waltz", "foxtrot"], "classical": ["classical", "ballet", "классик", "балет"],
        "neoclassical": ["neoclassical", "неоклассик"], "contemporary": ["contemporary", "контемп", "современн"],
        "modern": ["modern", "модерн"], "jazz": ["jazz", "джаз"], "hiphop": ["hip-hop", "hiphop", "street dance", "хип-хоп", "стрит"],
        "musical": ["musical", "мюзикл"], "show": ["show", "шоу", "cabaret"], "acro": ["acro", "circus", "акро", "цирк"],
        "kpop": ["k-pop", "kpop"], "folk": ["folk", "народн"],
    }
    genres = [g for g, kws in genre_rules.items() if any(k in low for k in kws)]
    ctype, region = "other", "other"
    if any(k in low for k in ("cruise", "ship", "liner", "круиз", "лайнер")): ctype, region = "cruise", "cruise_global"
    elif any(k in low for k in ("theme park", "park", "resort", "парк", "курорт")): ctype = "park"
    elif any(k in low for k in ("tour", "тур")): ctype = "tour"
    elif any(k in low for k in ("season", "сезон", "ensemble", "company", "theatre", "theater", "театр")): ctype = "season"
    elif any(k in low for k in ("show", "шоу")): ctype = "show"

    curr = "EUR" if ("€" in txt or "eur" in low) else ("GBP" if ("£" in txt or "gbp" in low) else "USD")
    period = "week" if any(w in low for w in ("/wk", "per week", "p/w", "weekly", "в неделю")) else "month"
    plausible = [float(x.replace(",", "")) for x in re.findall(r"(?:\$|€|£)\s*(\d{3,5}(?:,\d{3})?)", txt) if 150 <= float(x.replace(",", "")) <= 25000]
    title_line = re.split(r"[.!?\n]", txt)[0][:110].strip() or raw_item["src_name"]

    return {
        "is_dance_contract": True, "source_language": "ru" if re.search(r"[а-яА-ЯёЁ]", txt) else "en",
        "title_en": title_line, "title_ru": title_line, "employer": raw_item["src_name"],
        "country": "", "city": "", "region": region, "genres": genres or ["show"], "contract_type": ctype,
        "couple": True if any(k in low for k in ("couple", "pair", "пара", "дуэт")) else None,
        "compensation": {"amount_min": min(plausible) if plausible else None, "amount_max": max(plausible) if plausible else None, "currency": curr, "period": period},
        "benefits": {
            "housing": any(k in low for k in ("housing", "accommodation", "cabin", "жиль", "проживан")),
            "flights": any(k in low for k in ("flight", "airfare", "flights", "перел", "билет")),
            "meals": any(k in low for k in ("meals", "board", "food", "питан")),
            "visa_sponsored": any(k in low for k in ("visa", "work permit", "виз")), "visa_type": "",
        },
        "dates": {"start": "", "duration_months": None, "deadline": ""},
        "requirements": {"height": "", "age": "", "languages": [], "experience": ""},
        "contacts": {"website": raw_item["link"], "email": "", "phone": "", "social": "", "director": ""},
    }


async def gemini_extract_batches(new_items: list[dict], usage_path: Path) -> tuple[dict[str, dict], bool]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or not new_items: return {}, False
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    usage = load_json(usage_path, {"date": today, "count": 0})
    if usage.get("date") != today: usage = {"date": today, "count": 0}
    max_per_run, daily_cap = int(os.getenv("MAX_GEMINI_CALLS_PER_RUN", "75")), int(os.getenv("DAILY_GEMINI_LIMIT", "750"))
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    prompt = (
        "Extract structured dance/performing-arts contract JSON array from input items in any language. "
        "Do NOT treat generic navigation, search results, or Latin America region names as dance genre 'latin'. "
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
            if calls >= max_per_run or usage["count"] >= daily_cap: break
            chunk = new_items[i : i + batch_size]
            body = {
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [{"parts": [{"text": json.dumps([{"index": idx, "url": it["link"], "text": it["text"][:1600]} for idx, it in enumerate(chunk)], ensure_ascii=False)}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            }
            for attempt in range(3):
                calls += 1; usage["count"] += 1
                r = await client.post(endpoint, json=body)
                if r.status_code == 429: await asyncio.sleep(3.0 * (2 ** attempt)); continue
                if r.status_code >= 400: break
                try:
                    arr = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    if isinstance(arr, list):
                        used_ok = True
                        for row in arr:
                            idx = row.get("index")
                            if isinstance(idx, int) and 0 <= idx < len(chunk): out_map[chunk[idx]["hash"]] = row
                except Exception: pass
                break
    save_json(usage_path, usage)
    return out_map, used_ok


def resolve_emp(raw_name: str):
    low = (raw_name or "").strip().lower()
    for cid, (cname, site, verified, aliases) in CANONICAL_EMPLOYERS.items():
        if low == cname.lower() or any(a in low for a in aliases): return cname, cid, site, verified
    slug = "".join(c if c.isalnum() else "_" for c in low).strip("_") or "unknown"
    return (raw_name or "Unknown Employer").strip(), slug, "", False


def normalize_record(h: str, ext: dict, raw_item: dict, fx: dict, now_iso: str) -> dict | None:
    if not ext.get("is_dance_contract", True): return None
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
    if any(p in low_txt for p in ("pay a fee", "registration fee", "оплата за оформление", "взнос за кастинг")): flags.append("upfront_payment_mention")
    em = (cnt.get("email") or "").lower()
    if any(em.endswith("@" + d) for d in ("gmail.com", "yahoo.com", "mail.ru", "yandex.ru", "hotmail.com")): flags.append("free_email_contact")
    site = cnt.get("website") or emp_site
    if not site: flags.append("no_official_website")
    badges = (["High pay"] if tvs >= 3500 else []) + (["Verified"] if verified and not flags else (["Caution"] if flags else []))

    return {
        "id": h[:12], "is_demo": False,
        "title": {"en": ext.get("title_en") or "Dance Contract", "ru": ext.get("title_ru") or ext.get("title_en") or "Контракт для танцоров"},
        "employer": emp_name, "employer_canonical": emp_id,
        "location": {"country": ext.get("country") or "", "city": ext.get("city") or "", "region": ext.get("region") or "other"},
        "genres": ext.get("genres") or [], "contract_type": ext.get("contract_type") or "other", "couple": ext.get("couple"),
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
        key = sha(f"{rec['employer_canonical']}|{rec['contract_type']}|{'_'.join(sorted(rec['genres']))}|{(rec['title']['en'] or rec['title']['ru']).lower()[:45]}")[:14]
        if key not in merged:
            rec["id"] = key; merged[key] = rec
        else:
            cur, known = merged[key], {s["url"] for s in merged[key]["sources"]}
            for s in rec["sources"]:
                if s["url"] not in known: cur["sources"].append(s); known.add(s["url"])
            if rec["total_value_score"] > cur["total_value_score"]: cur["total_value_score"], cur["compensation"] = rec["total_value_score"], rec["compensation"]
            for b in rec["badges"]:
                if b not in cur["badges"]: cur["badges"].append(b)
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
                for k, v in r.json().get("rates", {}).items(): fx[k.upper()] = float(v)
    except Exception: pass

    sem = asyncio.Semaphore(14)

    async def bounded_fetch(client: httpx.AsyncClient, src: tuple):
        sid, name, url, kind, lang, req_setup = src
        async with sem:
            try:
                rows = await fetch_source(client, src)
                st = "online" if (rows or kind != "telegram") else "requires-setup"
                note = "" if rows else ("Telegram preview unavailable / empty" if kind == "telegram" else "")
                return rows, {"id": sid, "name": name, "url": url, "lang": lang, "status": st, "count": len(rows), "updated_at": now_iso, "note": note}
            except Exception as e:
                st = "requires-setup" if "requires-setup" in str(e) or req_setup else "error"
                return [], {"id": sid, "name": name, "url": url, "lang": lang, "status": st, "count": 0, "updated_at": now_iso, "note": str(e)[:150]}

    async with httpx.AsyncClient(timeout=14.0) as client:
        results = await asyncio.gather(*(bounded_fetch(client, s) for s in SOURCES))

    collected, health = [], []
    for rows, h_item in results: collected.extend(rows); health.append(h_item)

    raw_by_hash = {item["hash"]: item for item in collected}
    new_items = [item for h, item in raw_by_hash.items() if h not in seen]
    extracted, gemini_used = await gemini_extract_batches(new_items[:550], CACHE_DIR / "gemini_usage.json")

    parsed_records = []
    for h, item in list(raw_by_hash.items())[:550]:
        ext = extracted.get(h) or heuristic_extract(item)
        if ext:
            rec = normalize_record(h, ext, item, fx, now_iso)
            if rec: parsed_records.append(rec)
        seen[h] = now_iso

    deduped = dedup_and_sort(parsed_records)
    real_prev = [c for c in load_json(DATA_DIR / "contracts.json", []) if not c.get("is_demo")]
    final_contracts, is_demo_mode = (deduped, False) if deduped else ((real_prev, False) if real_prev else (DEMO_CONTRACTS, True))

    employers = load_json(DATA_DIR / "employers.json", {}) or dict(DEMO_EMPLOYERS)
    for c in final_contracts:
        eid = c["employer_canonical"]
        if eid not in employers:
            employers[eid] = {"name": c["employer"], "website": c["contacts"].get("website", ""), "positive_reviews": [], "negative_reviews": [], "reviews_status": "— (источники не найдены)", "red_flags": c.get("red_flags", [])}

    save_json(DATA_DIR / "contracts.json", final_contracts)
    save_json(DATA_DIR / "employers.json", employers)
    save_json(DATA_DIR / "sources_health.json", health)
    save_json(CACHE_DIR / "seen_hashes.json", seen)
    save_json(DATA_DIR / "meta.json", {"last_updated": now_iso, "is_demo_mode": is_demo_mode, "gemini_used": gemini_used, "total": len(final_contracts), "sources_total": len(SOURCES)})

    (DOCS_DIR / "data").mkdir(parents=True, exist_ok=True)
    for fname in ("contracts.json", "employers.json", "sources_health.json", "meta.json"):
        if (DATA_DIR / fname).exists(): (DOCS_DIR / "data" / fname).write_text((DATA_DIR / fname).read_text(encoding="utf-8"), encoding="utf-8")

    bot_tok, chat_id = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHAT_ID", "").strip()
    new_hp = [c for c in deduped if "High pay" in c.get("badges", [])][:8]
    if bot_tok and chat_id and new_hp:
        lines = ["<b>Dance Contract Radar — High pay</b>"] + [f"• {c['title']['ru']} (~${int(c['total_value_score'])}/мес) — <a href='{c['sources'][0]['url']}'>открыть</a>" for c in new_hp]
        async with httpx.AsyncClient(timeout=10.0) as c:
            await c.post(f"https://api.telegram.org/bot{bot_tok}/sendMessage", json={"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "HTML", "disable_web_page_preview": True})


if __name__ == "__main__":
    asyncio.run(main())
