#!/usr/bin/perl
use IO::Socket;
my $s = IO::Socket::INET->new(
    LocalPort => 8080,
    Type      => SOCK_STREAM,
    Reuse     => 1,
    Listen    => 50
) or die "Cannot bind: $!";
while (1) {
    my $c = $s->accept or next;
    print $c "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n{\"status\":\"ok\"}";
    close $c;
}
