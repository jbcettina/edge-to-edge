require 'json'

RSpec.describe 'Edge to Edge Art' do
  let(:works) { JSON.parse(File.read(File.join(__dir__, 'feed.json')))['works'] }
  let(:feed) { { 'base' => 'https://jbcettina.github.io/edge-to-edge/', 'works' => works.select { |w| w['title'].start_with?('Under the Wave', 'Two Cows', 'Vase of Flowers') } } }
  let(:mocks) { { 'https://jbcettina.github.io/edge-to-edge/feed.json' => { json: feed } } }

  %w[og_plus v2].each do |device|
    [nil, :portrait].each do |orientation|
      it "fills the screen on #{device} #{orientation}" do
        screen = trmnl.render(device:, orientation:, mocks:)
        box = screen.box('img')
        expect([box.left, box.top]).to all(be <= 1)
        expect(screen).to have_no_css('.caption')
        expect(screen).to have_no_overflow
        expect(screen).to fit_image_size_limit
      end
    end
  end

  %w[og_plus v2].each do |device|
    it "puts the caption over a picture that still fills the screen on #{device}" do
      plain = trmnl.render(device:, mocks:).box('img')
      screen = trmnl.render(device:, custom_fields: { caption: true }, mocks:)
      picture = screen.box('img')
      label = screen.box('.caption')
      expect([picture.left, picture.top, picture.width, picture.height]).to eq([plain.left, plain.top, plain.width, plain.height])
      expect(label.top).to be > picture.top
      expect(label.top + label.height).to be < picture.top + picture.height
      expect(screen).to have_no_overflow
      expect(screen).to fit_image_size_limit
    end
  end

  it 'fills a small screen shaped like the X' do
    screen = trmnl.render(device: 'amazon_kindle_7', custom_fields: { caption: true }, mocks:)
    expect(screen.box('img').width).to eq(800)
    expect(screen.box('img').height).to eq(600)
    expect(screen).to have_no_overflow
  end

  it 'says so when nothing matches' do
    expect(trmnl.render(device: 'og_plus', custom_fields: { search: 'submarine' }, mocks:)).to have_text('Nothing matched')
  end

  # The ten biggest files, which come closest to the X's limit.
  it 'keeps the most detailed pictures under the limit' do
    art = File.join(__dir__, '..', '_art')
    biggest = works.select { |w| w['orientation'] == 'landscape' }.max_by(10) { |w| File.size("#{art}/#{w['id']}-x.jpg") }
    biggest.each do |work|
      one = { 'https://jbcettina.github.io/edge-to-edge/feed.json' => { json: feed.merge('works' => [work]) } }
      expect(trmnl.render(device: 'v2', mocks: one)).to fit_image_size_limit
    end
  end

  { 'og_plus' => 'full', 'v2' => 'quadrant' }.each do |device, view|
    it "fits a long title and artist in the label on #{device} #{view}" do
      long = feed['works'].map { |w| w.merge('title' => 'A view of the city and harbor from the hill ' * 5, 'artist' => 'Somebody With a Very Long Name ' * 3) }
      screen = trmnl.render(view:, device:, custom_fields: { caption: true }, mocks: { 'https://jbcettina.github.io/edge-to-edge/feed.json' => { json: feed.merge('works' => long) } })
      picture = screen.box('img')
      label = screen.box('.caption')
      expect(label.left + label.width).to be <= picture.left + picture.width
      expect(screen).to have_no_overflow
    end
  end

  %w[half_horizontal half_vertical quadrant].product(%w[og_plus v2]).each do |view, device|
    it "draws #{view} on #{device}, with the caption inside the picture" do
      screen = trmnl.render(view:, device:, custom_fields: { caption: true }, mocks:)
      picture = screen.box('img')
      label = screen.box('.caption')
      expect(label.left + label.width).to be <= picture.left + picture.width
      expect(label.top).to be > picture.top
      expect(screen).to have_text(/Under the Wave|Two Cows|Vase of Flowers/)
    end
  end
end
