--
-- PostgreSQL database dump
--

\restrict 8eY1dD2egIPQW73OGFCumI297d8BeG31HxpnrUn6NcZGaMGCL0H8k9P6OqmX8Rs

-- Dumped from database version 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: portal; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA portal;


ALTER SCHEMA portal OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: appointments; Type: TABLE; Schema: portal; Owner: postgres
--

CREATE TABLE portal.appointments (
    id integer NOT NULL,
    patient_id integer,
    appointment_date date NOT NULL,
    appointment_time time without time zone NOT NULL,
    clinic character varying(100) NOT NULL,
    status character varying(20) DEFAULT 'scheduled'::character varying,
    notes text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE portal.appointments OWNER TO postgres;

--
-- Name: appointments_id_seq; Type: SEQUENCE; Schema: portal; Owner: postgres
--

CREATE SEQUENCE portal.appointments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE portal.appointments_id_seq OWNER TO postgres;

--
-- Name: appointments_id_seq; Type: SEQUENCE OWNED BY; Schema: portal; Owner: postgres
--

ALTER SEQUENCE portal.appointments_id_seq OWNED BY portal.appointments.id;


--
-- Name: assistance_requests; Type: TABLE; Schema: portal; Owner: postgres
--

CREATE TABLE portal.assistance_requests (
    id integer NOT NULL,
    patient_name character varying(100) NOT NULL,
    contact character varying(100) NOT NULL,
    request_type character varying(50) NOT NULL,
    description text,
    status character varying(20) DEFAULT 'open'::character varying,
    submitted_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE portal.assistance_requests OWNER TO postgres;

--
-- Name: assistance_requests_id_seq; Type: SEQUENCE; Schema: portal; Owner: postgres
--

CREATE SEQUENCE portal.assistance_requests_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE portal.assistance_requests_id_seq OWNER TO postgres;

--
-- Name: assistance_requests_id_seq; Type: SEQUENCE OWNED BY; Schema: portal; Owner: postgres
--

ALTER SEQUENCE portal.assistance_requests_id_seq OWNED BY portal.assistance_requests.id;


--
-- Name: health_notices; Type: TABLE; Schema: portal; Owner: postgres
--

CREATE TABLE portal.health_notices (
    id integer NOT NULL,
    title character varying(200) NOT NULL,
    content text NOT NULL,
    published_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    is_active boolean DEFAULT true
);


ALTER TABLE portal.health_notices OWNER TO postgres;

--
-- Name: health_notices_id_seq; Type: SEQUENCE; Schema: portal; Owner: postgres
--

CREATE SEQUENCE portal.health_notices_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE portal.health_notices_id_seq OWNER TO postgres;

--
-- Name: health_notices_id_seq; Type: SEQUENCE OWNED BY; Schema: portal; Owner: postgres
--

ALTER SEQUENCE portal.health_notices_id_seq OWNED BY portal.health_notices.id;


--
-- Name: patients; Type: TABLE; Schema: portal; Owner: postgres
--

CREATE TABLE portal.patients (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    ic_number character varying(20) NOT NULL,
    phone character varying(20),
    email character varying(100),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE portal.patients OWNER TO postgres;

--
-- Name: patients_id_seq; Type: SEQUENCE; Schema: portal; Owner: postgres
--

CREATE SEQUENCE portal.patients_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE portal.patients_id_seq OWNER TO postgres;

--
-- Name: patients_id_seq; Type: SEQUENCE OWNED BY; Schema: portal; Owner: postgres
--

ALTER SEQUENCE portal.patients_id_seq OWNED BY portal.patients.id;


--
-- Name: queue_status; Type: TABLE; Schema: portal; Owner: postgres
--

CREATE TABLE portal.queue_status (
    id integer NOT NULL,
    clinic character varying(100) NOT NULL,
    current_number integer DEFAULT 0,
    waiting integer DEFAULT 0,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE portal.queue_status OWNER TO postgres;

--
-- Name: queue_status_id_seq; Type: SEQUENCE; Schema: portal; Owner: postgres
--

CREATE SEQUENCE portal.queue_status_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE portal.queue_status_id_seq OWNER TO postgres;

--
-- Name: queue_status_id_seq; Type: SEQUENCE OWNED BY; Schema: portal; Owner: postgres
--

ALTER SEQUENCE portal.queue_status_id_seq OWNED BY portal.queue_status.id;


--
-- Name: appointments id; Type: DEFAULT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.appointments ALTER COLUMN id SET DEFAULT nextval('portal.appointments_id_seq'::regclass);


--
-- Name: assistance_requests id; Type: DEFAULT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.assistance_requests ALTER COLUMN id SET DEFAULT nextval('portal.assistance_requests_id_seq'::regclass);


--
-- Name: health_notices id; Type: DEFAULT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.health_notices ALTER COLUMN id SET DEFAULT nextval('portal.health_notices_id_seq'::regclass);


--
-- Name: patients id; Type: DEFAULT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.patients ALTER COLUMN id SET DEFAULT nextval('portal.patients_id_seq'::regclass);


--
-- Name: queue_status id; Type: DEFAULT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.queue_status ALTER COLUMN id SET DEFAULT nextval('portal.queue_status_id_seq'::regclass);


--
-- Name: appointments appointments_pkey; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.appointments
    ADD CONSTRAINT appointments_pkey PRIMARY KEY (id);


--
-- Name: assistance_requests assistance_requests_pkey; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.assistance_requests
    ADD CONSTRAINT assistance_requests_pkey PRIMARY KEY (id);


--
-- Name: health_notices health_notices_pkey; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.health_notices
    ADD CONSTRAINT health_notices_pkey PRIMARY KEY (id);


--
-- Name: patients patients_ic_number_key; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.patients
    ADD CONSTRAINT patients_ic_number_key UNIQUE (ic_number);


--
-- Name: patients patients_pkey; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.patients
    ADD CONSTRAINT patients_pkey PRIMARY KEY (id);


--
-- Name: queue_status queue_status_pkey; Type: CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.queue_status
    ADD CONSTRAINT queue_status_pkey PRIMARY KEY (id);


--
-- Name: appointments appointments_patient_id_fkey; Type: FK CONSTRAINT; Schema: portal; Owner: postgres
--

ALTER TABLE ONLY portal.appointments
    ADD CONSTRAINT appointments_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES portal.patients(id);


--
-- Name: SCHEMA portal; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA portal TO portal_app;


--
-- Name: TABLE appointments; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE portal.appointments TO portal_app;


--
-- Name: SEQUENCE appointments_id_seq; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,USAGE ON SEQUENCE portal.appointments_id_seq TO portal_app;


--
-- Name: TABLE assistance_requests; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE portal.assistance_requests TO portal_app;


--
-- Name: SEQUENCE assistance_requests_id_seq; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,USAGE ON SEQUENCE portal.assistance_requests_id_seq TO portal_app;


--
-- Name: TABLE health_notices; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE portal.health_notices TO portal_app;


--
-- Name: SEQUENCE health_notices_id_seq; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,USAGE ON SEQUENCE portal.health_notices_id_seq TO portal_app;


--
-- Name: TABLE patients; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE portal.patients TO portal_app;


--
-- Name: SEQUENCE patients_id_seq; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,USAGE ON SEQUENCE portal.patients_id_seq TO portal_app;


--
-- Name: TABLE queue_status; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE portal.queue_status TO portal_app;


--
-- Name: SEQUENCE queue_status_id_seq; Type: ACL; Schema: portal; Owner: postgres
--

GRANT SELECT,USAGE ON SEQUENCE portal.queue_status_id_seq TO portal_app;


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: portal; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA portal GRANT SELECT,USAGE ON SEQUENCES TO portal_app;


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: portal; Owner: postgres
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA portal GRANT SELECT,INSERT,UPDATE ON TABLES TO portal_app;


--
-- PostgreSQL database dump complete
--

\unrestrict 8eY1dD2egIPQW73OGFCumI297d8BeG31HxpnrUn6NcZGaMGCL0H8k9P6OqmX8Rs

