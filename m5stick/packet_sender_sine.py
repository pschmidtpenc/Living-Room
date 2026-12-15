import socket
import time
import sys
import argparse
import math

# Parse command line arguments
parser = argparse.ArgumentParser(description='Send UDP packets with sinusoid values scaled as frequency')
parser.add_argument('--ip', default="192.168.226.212", help='Destination IP address')
parser.add_argument('--port', type=int, default=5555, help='Destination UDP port')
parser.add_argument('--max_freq', type=int, default=500, help='Maximum frequency for scaling (Hz)')
parser.add_argument('--cycles', type=int, default=4, help='Number of sweep cycles to perform (0 for infinite)')
parser.add_argument('--message', help='Custom message to send (overrides sinusoid sweep)')
parser.add_argument('--rate', type=float, default=0.00005, help='Time between samples (seconds)')
parser.add_argument('--duration', type=float, default=2.0, help='Duration of one complete sinusoid cycle (seconds)')

args = parser.parse_args()

UDP_IP = args.ip
UDP_PORT = args.port

print(f"UDP target IP: {UDP_IP}")
print(f"UDP target port: {UDP_PORT}")

# Create socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2)  # Set a 2-second timeout for receiving

def send_sinusoid_stream(max_frequency, cycle_duration, sample_rate):
    """Send a continuous sinusoid where the value IS the frequency (0 to max_frequency)"""
    start_time = time.time()
    sample_count = 0
    
    try:
        while True:
            current_time = time.time()
            elapsed = current_time - start_time
            
            # Calculate normalized sinusoid value (0 to 1)
            # Using (1 - cos)/2 to transform from [-1,1] to [0,1] starting at 0
            normalized_value = (1 - math.cos(2 * math.pi * elapsed / cycle_duration)) / 2
            
            # Scale to frequency range (0 to max_frequency) and convert to integer
            frequency = int(normalized_value * max_frequency)
            
            # Format and send the message
            MESSAGE = f"f={frequency}".encode('utf-8')
            sock.sendto(MESSAGE, (UDP_IP, UDP_PORT))
            
            # Print progress (update every 10 samples)
            if sample_count % 10 == 0:
                print(f"t={elapsed:.2f}s, freq={frequency} Hz", end="\r")
            
            # Sleep for the sample interval
            time.sleep(sample_rate)
            sample_count += 1
            
    except KeyboardInterrupt:
        print(f"\nStream ended by user. Sent {sample_count} samples over {elapsed:.2f} seconds.")

try:
    # If a custom message is provided, send just that
    if len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
        MESSAGE = sys.argv[1].encode('utf-8')
        print(f"Sending UDP message: {MESSAGE} to {UDP_IP}:{UDP_PORT}")
        sock.sendto(MESSAGE, (UDP_IP, UDP_PORT))
    elif args.message:
        MESSAGE = args.message.encode('utf-8')
        print(f"Sending UDP message: {MESSAGE} to {UDP_IP}:{UDP_PORT}")
        sock.sendto(MESSAGE, (UDP_IP, UDP_PORT))
    else:
        # Run the sinusoid stream for specified cycles
        if args.cycles == 0:
            print(f"Starting continuous frequency sinusoid (0 to {args.max_freq} Hz)")
            print("Press Ctrl+C to stop")
            send_sinusoid_stream(args.max_freq, args.duration, args.rate)
        else:
            print(f"Starting frequency sinusoid for {args.cycles} cycles")
            print("Press Ctrl+C to stop early")
            
            total_duration = args.duration * args.cycles
            start_time = time.time()
            sample_count = 0
            
            while time.time() - start_time < total_duration:
                current_time = time.time()
                elapsed = current_time - start_time
                
                # Calculate normalized sinusoid value (0 to 1)
                # Using (1 - cos)/2 to transform from [-1,1] to [0,1] starting at 0
                normalized_value = (1 - math.cos(2 * math.pi * elapsed / args.duration)) / 2
                
                # Scale to frequency range (0 to max_frequency) and convert to integer
                frequency = int(normalized_value * args.max_freq)
                
                # Format and send the message
                MESSAGE = f"f={frequency}".encode('utf-8')
                sock.sendto(MESSAGE, (UDP_IP, UDP_PORT))
                
                # Print progress (update every 10 samples)
                if sample_count % 10 == 0:
                    current_cycle = int(elapsed / args.duration) + 1
                    cycle_progress = (elapsed % args.duration) / args.duration * 100
                    print(f"Cycle {current_cycle}/{args.cycles} - {cycle_progress:.1f}% - freq={frequency} Hz", end="\r")
                
                # Sleep for the sample interval
                time.sleep(args.rate)
                sample_count += 1
            
            print(f"\nCompleted {args.cycles} cycles. Sent {sample_count} samples.")
    
    # Try to receive a response
    print("Waiting for final acknowledgment...")
    try:
        data, addr = sock.recvfrom(1024)
        print(f"Received response: {data.decode('utf-8')} from {addr}")
    except socket.timeout:
        print("No response received (timeout)")
        
except Exception as e:
    print(f"Error: {e}")
finally:
    sock.close()