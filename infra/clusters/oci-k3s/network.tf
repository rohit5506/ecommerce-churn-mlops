resource "oci_core_vcn" "k3s_vcn" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = ["10.1.0.0/16"]
  display_name   = "mlops-k3s-vcn"
  dns_label      = "mlopsvcn"
}

resource "oci_core_internet_gateway" "k3s_igw" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.k3s_vcn.id
  display_name   = "mlops-k3s-igw"
  enabled        = true
}

resource "oci_core_route_table" "k3s_rt" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.k3s_vcn.id
  display_name   = "mlops-k3s-public-rt"

  route_rules {
    network_entity_id = oci_core_internet_gateway.k3s_igw.id
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
  }
}

resource "oci_core_security_list" "k3s_sl" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.k3s_vcn.id
  display_name   = "mlops-k3s-public-sl"

  egress_security_rules {
    protocol    = "all"
    destination = "0.0.0.0/0"
  }

  ingress_security_rules {
    protocol = "6" # TCP
    source   = "0.0.0.0/0"
    tcp_options {
      min = 22
      max = 22
    }
  }

  ingress_security_rules {
    protocol = "6" # TCP
    source   = "0.0.0.0/0"
    tcp_options {
      min = 80
      max = 80
    }
  }

  ingress_security_rules {
    protocol = "6" # TCP
    source   = "0.0.0.0/0"
    tcp_options {
      min = 443
      max = 443
    }
  }

  ingress_security_rules {
    protocol = "6" # TCP
    source   = var.admin_cidr
    tcp_options {
      min = 6443
      max = 6443
    }
  }
}

resource "oci_core_subnet" "k3s_public_subnet" {
  compartment_id             = var.compartment_ocid
  vcn_id                     = oci_core_vcn.k3s_vcn.id
  cidr_block                 = "10.1.1.0/24"
  display_name               = "mlops-k3s-public-subnet"
  dns_label                  = "mlopspub"
  prohibit_public_ip_on_vnic = false
  route_table_id             = oci_core_route_table.k3s_rt.id
  security_list_ids          = [oci_core_security_list.k3s_sl.id]
}
